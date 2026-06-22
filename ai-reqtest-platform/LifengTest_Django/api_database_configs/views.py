from django.shortcuts import get_object_or_404
from rest_framework.permissions import IsAuthenticated

from lifengtest_django.viewsets import BaseModelViewSet
from lifengtest_django.permissions import HasModelPermission
from lifengtest_django.api_permissions import IsProjectMemberForResource

from .models import ApiDatabaseConfig
from .serializers import ApiDatabaseConfigSerializer


class ApiDatabaseConfigViewSet(BaseModelViewSet):
    serializer_class = ApiDatabaseConfigSerializer

    def get_permissions(self):
        return [IsAuthenticated(), HasModelPermission(), IsProjectMemberForResource()]

    def get_queryset(self):
        project_pk = self.kwargs.get('project_pk')
        return ApiDatabaseConfig.objects.filter(project_id=project_pk)

    def perform_create(self, serializer):
        from projects.models import Project
        project = get_object_or_404(Project, pk=self.kwargs.get('project_pk'))
        serializer.save(created_by=self.request.user, project=project)
