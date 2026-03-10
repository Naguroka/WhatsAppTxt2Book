import { createContext, useContext } from 'react';
import { supabase } from './supabaseClient.js';

const SupabaseContext = createContext(supabase);

export function SupabaseProvider({ children }) {
  return <SupabaseContext.Provider value={supabase}>{children}</SupabaseContext.Provider>;
}

export function useSupabase() {
  const client = useContext(SupabaseContext);
  if (!client) {
    throw new Error('useSupabase must be used inside SupabaseProvider');
  }
  return client;
}
