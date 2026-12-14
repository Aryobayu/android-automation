"""Error taxonomy untuk agent automation.

Semua error yang bisa diprediksi harus turun dari AgentError supaya runtime
bisa membedakan transient (boleh retry) vs fatal (harus berhenti).
"""
from __future__ import annotations


class AgentError(RuntimeError):
    """Base error agent."""


class ConfigError(AgentError):
    """config.yaml tidak valid."""


class DeviceOffline(AgentError):
    """Device tidak terhubung / ADB tidak merespons."""


class DeviceBusy(AgentError):
    """Device sedang dipakai run lain."""


class AppNotFound(AgentError):
    """Package/activity tidak ditemukan."""


class ElementNotFound(AgentError):
    """Elemen UI tidak ditemukan."""


class ActionTimeout(AgentError):
    """Aksi melewati batas waktu."""


class AssertionFailed(AgentError):
    """Verifikasi hasil tidak sesuai harapan."""


class GoalError(AgentError):
    """Goal navigasi tidak valid atau tidak bisa dicapai."""


class BrowserError(AgentError):
    """Chrome DevTools Protocol gagal / halaman tidak bisa diakses."""


class BrowserChallenge(BrowserError):
    """Halaman menampilkan bot challenge; harus diserahkan ke manusia."""


class TermuxError(AgentError):
    """Eksekusi perintah Termux gagal."""


class FileOperationError(AgentError):
    """Operasi file (push/pull/unzip/install) gagal."""


class SafetyViolation(AgentError):
    """Aksi diblokir safety policy."""


class WorkflowError(AgentError):
    """Definisi/eksekusi workflow tidak valid."""


class WorkflowAborted(WorkflowError):
    """Workflow dihentikan karena step gagal."""


class PlannerError(AgentError):
    """Planner tidak bisa membuat rencana."""


class TransientError(AgentError):
    """Error sementara yang aman untuk di-retry."""


TRANSIENT_ERRORS = (DeviceOffline, ActionTimeout, TransientError)


def is_transient(exc: BaseException) -> bool:
    return isinstance(exc, TRANSIENT_ERRORS)


def is_retryable(exc: BaseException) -> bool:
    """Safety dan workflow invalid tidak boleh di-retry."""
    if isinstance(exc, (SafetyViolation, WorkflowError, ConfigError)):
        return False
    return True
