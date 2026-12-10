from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from core import ai

from .models import ChatMessage

HISTORY_LIMIT = 20  # messages sent to Gemini as context
MAX_MESSAGE_LENGTH = 2000

SUGGESTIONS = [
    "Why are my plant's leaves turning yellow?",
    "How often should I water a snake plant?",
    "Best indoor plants for low light?",
    "How do I get rid of aphids naturally?",
]


@login_required
def chat(request):
    chat_messages = ChatMessage.objects.filter(user=request.user)
    return render(request, "chatbot/chat.html", {"chat_messages": chat_messages, "suggestions": SUGGESTIONS})


@login_required
@require_POST
def send(request):
    wants_json = request.headers.get("x-requested-with") == "XMLHttpRequest"
    text = request.POST.get("message", "").strip()[:MAX_MESSAGE_LENGTH]
    if not text:
        if wants_json:
            return JsonResponse({"error": "Please type a message."}, status=400)
        return redirect("chatbot:chat")

    recent = list(ChatMessage.objects.filter(user=request.user).order_by("-created_at", "-id")[:HISTORY_LIMIT])
    history = [(m.role, m.text) for m in reversed(recent)]

    try:
        reply = ai.chat_reply(history, text)
    except ai.AIError as exc:
        if wants_json:
            return JsonResponse({"error": str(exc)}, status=502)
        from django.contrib import messages

        messages.error(request, str(exc))
        return redirect("chatbot:chat")

    ChatMessage.objects.create(user=request.user, role=ChatMessage.Role.USER, text=text)
    ChatMessage.objects.create(user=request.user, role=ChatMessage.Role.MODEL, text=reply)

    if wants_json:
        return JsonResponse({"reply": reply})
    return redirect("chatbot:chat")


@login_required
@require_POST
def clear(request):
    ChatMessage.objects.filter(user=request.user).delete()
    return redirect("chatbot:chat")
