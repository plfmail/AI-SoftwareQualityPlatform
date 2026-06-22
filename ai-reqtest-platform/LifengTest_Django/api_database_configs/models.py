from django.db import models
from django.contrib.auth.models import User


class ApiDatabaseConfig(models.Model):
    name = models.CharField(max_length=100)
    project = models.ForeignKey(
        'projects.Project',
        on_delete=models.CASCADE,
        related_name='api_database_configs',
    )
    db_type = models.CharField(max_length=50, default='mysql')
    host = models.CharField(max_length=255)
    port = models.IntegerField(default=3306)
    database = models.CharField(max_length=255)
    username = models.CharField(max_length=255)
    password = models.CharField(max_length=500, blank=True, default='')
    description = models.TextField(blank=True, default='')
    created_by = models.ForeignKey(
        User, on_delete=models.SET_NULL, null=True, related_name='api_db_created'
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['created_at']

    def __str__(self):
        return self.name
