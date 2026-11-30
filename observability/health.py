from fastapi import FastAPI


def setup_health(app: FastAPI, service_name: str):

    @app.get("/health/live", include_in_schema=False)
    def health_live():
        return {
            "status": "ok",
            "service": service_name,
        }