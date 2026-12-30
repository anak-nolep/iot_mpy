# Compatibility shim so `import supabase` in boot.py loads supabase_micro
from supabase_micro import *
from supabase_micro import create_client, SupabaseClient
