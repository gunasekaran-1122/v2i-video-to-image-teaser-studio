from app.tasks.celery_app import celery_app


def test_video_and_teaser_tasks_are_registered() -> None:
    celery_app.loader.import_default_modules()

    assert "app.tasks.video_tasks.process_video" in celery_app.tasks
    assert "app.tasks.generation_tasks.generate_teaser" in celery_app.tasks
    assert "app.tasks.poster_tasks.generate_poster" not in celery_app.tasks
