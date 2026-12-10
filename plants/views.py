from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core import ai
from core.images import InvalidImage, make_thumbnail_data_url, read_upload

from .forms import PhotoForm, ReportForm
from .models import CareReport, DiseaseScan, Identification


def _run_ai(request, form, template, ai_func, save_func, extra_args=()):
    """Shared flow: validate photo -> call Gemini -> save record -> redirect to it."""
    if request.method == "POST" and form.is_valid():
        try:
            image, mime = read_upload(form.cleaned_data["photo"])
            result = ai_func(image, mime, *extra_args)
        except (InvalidImage, ai.AIError) as exc:
            form.add_error(None, str(exc))
        else:
            record = save_func(result, make_thumbnail_data_url(image))
            return redirect(record)
    return render(request, template, {"form": form})


# ------------------------------------------------------------
# Plant identification
# ------------------------------------------------------------

@login_required
def identify(request):
    form = PhotoForm(request.POST or None, request.FILES or None)

    def save(result, thumb):
        return Identification.objects.create(
            user=request.user,
            image=thumb,
            plant_name=result.plant_name.strip(),
            scientific_name=result.scientific_name.strip(),
            confidence=result.confidence,
            description=result.description,
            care_tips=result.care_tips,
            is_healthy=result.is_healthy,
        )

    if request.method == "POST":
        return _run_ai(request, form, "plants/identify.html", ai.identify_plant, save)
    return render(
        request,
        "plants/identify.html",
        {"form": form, "recent": Identification.objects.filter(user=request.user)[:4]},
    )


@login_required
def identification_detail(request, pk):
    item = get_object_or_404(Identification, pk=pk, user=request.user)
    return render(request, "plants/identification_detail.html", {"item": item})


@login_required
@require_POST
def toggle_favorite(request, pk):
    item = get_object_or_404(Identification, pk=pk, user=request.user)
    item.is_favorite = not item.is_favorite
    item.save(update_fields=["is_favorite"])
    return redirect(request.POST.get("next") or item.get_absolute_url())


# ------------------------------------------------------------
# Disease detection
# ------------------------------------------------------------

@login_required
def disease(request):
    form = PhotoForm(request.POST or None, request.FILES or None)

    def save(result, thumb):
        return DiseaseScan.objects.create(
            user=request.user,
            image=thumb,
            disease_name=result.disease_name.strip() or "Unknown",
            confidence=result.confidence,
            description=result.description,
            symptoms=result.symptoms,
            treatment=result.treatment,
            prevention=result.prevention,
            is_healthy=result.is_healthy,
        )

    if request.method == "POST":
        return _run_ai(request, form, "plants/disease.html", ai.detect_disease, save)
    return render(
        request,
        "plants/disease.html",
        {"form": form, "recent": DiseaseScan.objects.filter(user=request.user)[:4]},
    )


@login_required
def disease_detail(request, pk):
    item = get_object_or_404(DiseaseScan, pk=pk, user=request.user)
    return render(request, "plants/disease_detail.html", {"item": item})


# ------------------------------------------------------------
# Plant care reports
# ------------------------------------------------------------

@login_required
def report_new(request):
    form = ReportForm(request.POST or None, request.FILES or None)

    def save(result, thumb):
        return CareReport.objects.create(
            user=request.user,
            image=thumb,
            plant_name=result.plant_name.strip() or "Unknown plant",
            scientific_name=result.scientific_name.strip(),
            category=result.category,
            identification_confidence=result.identification_confidence,
            health_status=result.health_status,
            health_score=result.health_score,
            overview=result.overview,
            sunlight=result.sunlight,
            watering=result.watering,
            soil=result.soil,
            temperature=result.temperature,
            humidity=result.humidity,
            fertilizer=result.fertilizer,
            symptoms=result.symptoms,
            recommendations=result.recommendations,
            care_schedule=[task.model_dump() for task in result.care_schedule],
        )

    hint = form.cleaned_data.get("plant_hint", "") if request.method == "POST" and form.is_valid() else ""
    return _run_ai(request, form, "plants/report_new.html", ai.generate_care_report, save, (hint,))


@login_required
def report_detail(request, pk):
    item = get_object_or_404(CareReport, pk=pk, user=request.user)
    return render(request, "plants/report_detail.html", {"item": item})


@login_required
def report_list(request):
    reports = CareReport.objects.filter(user=request.user)
    return render(request, "plants/report_list.html", {"reports": reports})


# ------------------------------------------------------------
# History (all records) and delete
# ------------------------------------------------------------

@login_required
def history(request):
    tab = request.GET.get("tab", "plants")
    q = request.GET.get("q", "").strip()
    if tab == "scans":
        items = DiseaseScan.objects.filter(user=request.user)
        if q:
            items = items.filter(disease_name__icontains=q)
    elif tab == "favorites":
        items = Identification.objects.filter(user=request.user, is_favorite=True)
    else:
        tab = "plants"
        items = Identification.objects.filter(user=request.user)
        if q:
            items = items.filter(Q(plant_name__icontains=q) | Q(scientific_name__icontains=q))
    return render(request, "plants/history.html", {"items": items, "tab": tab, "q": q})


MODELS = {"identification": Identification, "scan": DiseaseScan, "report": CareReport}


@login_required
@require_POST
def delete_record(request, kind, pk):
    model = MODELS.get(kind)
    if model is None:
        return redirect("plants:history")
    get_object_or_404(model, pk=pk, user=request.user).delete()
    messages.success(request, "Deleted.")
    return redirect(request.POST.get("next") or "plants:history")
