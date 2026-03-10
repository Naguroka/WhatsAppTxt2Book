import { createClient } from '@supabase/supabase-js';

const FALLBACK_URL = 'https://fjuxexeojzwscxmyxqlr.supabase.co';
const FALLBACK_ANON_KEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImZqdXhleGVvanp3c2N4bXl4cWxyIiwicm9sZSI6ImFub24iLCJpYXQiOjE3NTg0MjAyNTAsImV4cCI6MjA3Mzk5NjI1MH0.eRhkMenyIBMKEQIkwEXPWj4-NfRYrp0EYjLthUcBRdI';

const SUPABASE_URL = import.meta.env?.VITE_SUPABASE_URL ?? FALLBACK_URL;
const SUPABASE_ANON_KEY = import.meta.env?.VITE_SUPABASE_ANON_KEY ?? FALLBACK_ANON_KEY;

if (!SUPABASE_URL || !SUPABASE_ANON_KEY) {
  throw new Error('Supabase credentials are missing. Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY.');
}

export const supabase = createClient(SUPABASE_URL, SUPABASE_ANON_KEY, {
  auth: {
    persistSession: true,
    detectSessionInUrl: true,
    autoRefreshToken: true,
  },
});
