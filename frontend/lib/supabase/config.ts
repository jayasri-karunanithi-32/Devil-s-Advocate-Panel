export function getSupabaseConfig() {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const anonKey = process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;

  const isConfigured =
    Boolean(url) &&
    Boolean(anonKey) &&
    url !== "your_supabase_project_url" &&
    anonKey !== "your_supabase_anon_key" &&
    url!.startsWith("http");

  return {
    url: url ?? "",
    anonKey: anonKey ?? "",
    isConfigured,
  };
}
