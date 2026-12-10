from django.conf import settings
from django.db import models
from django.urls import reverse


class OwnedRecord(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="%(class)ss")
    image = models.TextField(blank=True, help_text="Thumbnail stored as a data URL.")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]


class Identification(OwnedRecord):
    plant_name = models.CharField(max_length=200, blank=True)
    scientific_name = models.CharField(max_length=200, blank=True)
    confidence = models.FloatField(default=0)
    description = models.TextField(blank=True)
    care_tips = models.TextField(blank=True)
    is_healthy = models.BooleanField(default=True)
    is_favorite = models.BooleanField(default=False)

    class Meta(OwnedRecord.Meta):
        verbose_name = "plant identification"

    def __str__(self):
        return self.plant_name or "Unidentified plant"

    @property
    def identified(self):
        return bool(self.plant_name) and self.confidence > 0

    def get_absolute_url(self):
        return reverse("plants:identification_detail", args=[self.pk])


class DiseaseScan(OwnedRecord):
    disease_name = models.CharField(max_length=200)
    confidence = models.FloatField(default=0)
    description = models.TextField(blank=True)
    symptoms = models.TextField(blank=True)
    treatment = models.TextField(blank=True)
    prevention = models.TextField(blank=True)
    is_healthy = models.BooleanField(default=False)

    class Meta(OwnedRecord.Meta):
        verbose_name = "disease scan"

    def __str__(self):
        return self.disease_name

    def get_absolute_url(self):
        return reverse("plants:disease_detail", args=[self.pk])

    @staticmethod
    def _lines(text):
        return [line.strip(" -•*\t") for line in text.splitlines() if line.strip(" -•*\t")]

    @property
    def symptom_list(self):
        return self._lines(self.symptoms)

    @property
    def treatment_list(self):
        return self._lines(self.treatment)

    @property
    def prevention_list(self):
        return self._lines(self.prevention)


class CareReport(OwnedRecord):
    plant_name = models.CharField(max_length=200)
    scientific_name = models.CharField(max_length=200, blank=True)
    category = models.CharField(max_length=100, blank=True)
    identification_confidence = models.FloatField(default=0)
    health_status = models.CharField(max_length=50, blank=True)
    health_score = models.PositiveSmallIntegerField(default=0)
    overview = models.TextField(blank=True)
    sunlight = models.TextField(blank=True)
    watering = models.TextField(blank=True)
    soil = models.TextField(blank=True)
    temperature = models.TextField(blank=True)
    humidity = models.TextField(blank=True)
    fertilizer = models.TextField(blank=True)
    symptoms = models.JSONField(default=list, blank=True)
    recommendations = models.JSONField(default=list, blank=True)
    care_schedule = models.JSONField(default=list, blank=True)

    class Meta(OwnedRecord.Meta):
        verbose_name = "plant care report"

    def __str__(self):
        return f"Care report: {self.plant_name}"

    def get_absolute_url(self):
        return reverse("plants:report_detail", args=[self.pk])

    @property
    def health_level(self):
        if self.health_score >= 75:
            return "good"
        if self.health_score >= 45:
            return "warn"
        return "bad"
