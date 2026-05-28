"""Disabled-by-default optional external adapters."""

from marketing_agentic_rag_os.adapters.base import AdapterStatus, OptionalAdapterConfig
from marketing_agentic_rag_os.adapters.dpro import DProAdapter
from marketing_agentic_rag_os.adapters.notion import NotionAdapter
from marketing_agentic_rag_os.adapters.squad_beyond import SquadBeyondAdapter
from marketing_agentic_rag_os.adapters.supabase import SupabaseAdapter

__all__ = [
    "AdapterStatus",
    "DProAdapter",
    "NotionAdapter",
    "OptionalAdapterConfig",
    "SquadBeyondAdapter",
    "SupabaseAdapter",
]
