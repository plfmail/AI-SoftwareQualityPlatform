from rest_framework import serializers
from .models import ApiDatabaseConfig


class ApiDatabaseConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApiDatabaseConfig
        fields = '__all__'
        read_only_fields = ['project', 'created_by', 'created_at', 'updated_at']
