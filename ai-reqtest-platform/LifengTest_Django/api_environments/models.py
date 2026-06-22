from django.db import models
from django.contrib.auth.models import User


class ApiEnvironment(models.Model):
    name = models.CharField(max_length=100)
    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.CASCADE,
        related_name='api_environments',
    )
    base_url = models.CharField(max_length=500, blank=True, default='')
    description = models.TextField(blank=True, default='')
    is_default = models.BooleanField(default=False)
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name='api_env_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return self.name


class ApiEnvironmentVariable(models.Model):
    environment = models.ForeignKey(
        ApiEnvironment,
        on_delete=models.CASCADE,
        related_name='variables',
    )
    key = models.CharField(max_length=200)
    value = models.TextField(blank=True, default='')
    description = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['key']

    def __str__(self):
        return f'{self.environment.name}/{self.key}'


class ApiGlobalRequestHeader(models.Model):
    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.CASCADE,
        related_name='api_global_headers',
    )
    key = models.CharField(max_length=200)
    value = models.TextField(blank=True, default='')
    description = models.TextField(blank=True, default='')
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name='api_header_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['key']

    def __str__(self):
        return f'{self.key}'
