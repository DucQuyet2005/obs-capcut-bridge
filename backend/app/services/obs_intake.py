"""Persistence glue for recordings reported by OBS's event thread."""

import logging

from app.database import SessionLocal
from app.services.recordings import RecordingInputError, RecordingService

logger = logging.getLogger(__name__)


def register_obs_recording(path: str) -> None:
    """Register an OBS recording in an isolated session; recording intake never creates jobs."""
    try:
        with SessionLocal() as session:
            RecordingService(session).register(path, "obs_event")
    except Exception as exc:  # noqa: BLE001
        if isinstance(exc, RecordingInputError):
            logger.warning("Could not register OBS recording (%s)", exc.code)
        else:
            logger.warning("Could not register OBS recording (%s)", type(exc).__name__)

