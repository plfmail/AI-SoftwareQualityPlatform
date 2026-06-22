from rest_framework import serializers
from .models import ApiEnvironment, ApiEnvironmentVariable, ApiGlobalRequestHeader


class ApiEnvironmentVariableSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApiEnvironmentVariable
        fields = '__all__'


class ApiEnvironmentSerializer(serializers.ModelSerializer):
    variables = ApiEnvironmentVariableSerializer(many=True, read_only=True)

    class Meta:
        model = ApiEnvironment
        fields = '__all__'
        read_only_fields = ['project', 'created_by', 'created_at', 'updated_at']


class ApiGlobalRequestHeaderSerializer(serializers.ModelSerializer):
    class Meta:
        model = ApiGlobalRequestHeader
        fields = '__all__'
        read_only_fields = ['project', 'created_by', 'created_at', 'updated_at']
