from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("tasks/", views.task_list, name="task_list"),
    path("tasks/important/", views.task_list, {"preset_id": None}, name="important_tasks"),
    path("tasks/completed/", views.completed_tasks, name="completed_tasks"),
    path("tasks/preset/<int:preset_id>/", views.task_list, name="preset_tasks"),
    path("tasks/preset/<int:preset_id>/random/", views.task_random, name="task_random"),
    path("tasks/new/", views.task_create, name="task_create"),
    path("tasks/<int:pk>/", views.task_detail, name="task_detail"),
    path("tasks/<int:pk>/edit/", views.task_edit, name="task_edit"),
    path("tasks/<int:pk>/delete/", views.task_delete, name="task_delete"),
    path("tasks/<int:pk>/done/", views.task_toggle_done, name="task_toggle_done"),
]
