import { createClient } from "@supabase/supabase-js";

// Read-only anon key on purpose -- the dashboard never writes. All state
// transitions happen through the backend's signed /decision/{token}
// webhook, not from the client.
export const supabase = createClient(
  process.env.NEXT_PUBLIC_SUPABASE_URL!,
  process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY!
);
