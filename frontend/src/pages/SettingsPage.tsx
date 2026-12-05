import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Check,
  Cpu,
  Database,
  KeyRound,
  LogOut,
  Network,
  Save,
  Settings as SettingsIcon,
  Sparkles,
  UserCog,
  Waypoints,
} from "lucide-react";
import { api, ApiError } from "@/services/api";
import { useAsync } from "@/hooks/useAsync";
import { PageHeader } from "@/components/ui/PageHeader";
import { LoadingBlock } from "@/components/ui/Spinner";
import { toast } from "@/store/ui";
import { useAuthStore } from "@/store/auth";
import { titleCase } from "@/lib/format";

const FEATURE_LABELS: Record<string, string> = {
  neo4j: "Neo4j",
  redis: "Redis",
  llm: "LLM",
  sentence_transformers: "Sentence Transformers",
  spacy: "spaCy",
};

export function SettingsPage() {
  const { user, setUser, logout } = useAuthStore();
  const navigate = useNavigate();
  const { data: preferences, loading, reload } = useAsync(() => api.preferences(), []);
  const { data: system } = useAsync(() => api.systemInfo(), []);
  const { data: health } = useAsync(() => api.health(), []);

  const [displayName, setDisplayName] = useState(user?.display_name || "");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [theme, setTheme] = useState("dark");
  const [layout, setLayout] = useState("force");
  const [graphLimit, setGraphLimit] = useState(150);
  const [savingProfile, setSavingProfile] = useState(false);
  const [savingPassword, setSavingPassword] = useState(false);
  const [savingPrefs, setSavingPrefs] = useState(false);

  useEffect(() => {
    if (user) setDisplayName(user.display_name);
  }, [user]);

  useEffect(() => {
    if (preferences) {
      setTheme(preferences.theme);
      setLayout(preferences.default_layout);
      setGraphLimit(preferences.graph_limit);
    }
  }, [preferences]);

  const saveProfile = async () => {
    if (!displayName.trim()) {
      toast.error("Display name cannot be empty.");
      return;
    }
    setSavingProfile(true);
    try {
      const updated = await api.updateMe(displayName.trim());
      setUser(updated);
      toast.success("Profile updated.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Update failed");
    } finally {
      setSavingProfile(false);
    }
  };

  const savePassword = async () => {
    if (newPassword.length < 8) {
      toast.error("New password must be at least 8 characters.");
      return;
    }
    setSavingPassword(true);
    try {
      await api.changePassword(currentPassword, newPassword);
      setCurrentPassword("");
      setNewPassword("");
      toast.success("Password changed. Other sessions were revoked.");
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Password change failed");
    } finally {
      setSavingPassword(false);
    }
  };

  const savePreferences = async () => {
    setSavingPrefs(true);
    try {
      await api.updatePreferences({ theme, default_layout: layout, graph_limit: graphLimit });
      toast.success("Preferences saved.");
      void reload();
    } catch (err) {
      toast.error(err instanceof ApiError ? err.message : "Could not save preferences");
    } finally {
      setSavingPrefs(false);
    }
  };

  if (loading && !preferences) return <LoadingBlock label="Loading settings…" />;

  return (
    <div className="animate-fade-up">
      <PageHeader eyebrow="Configuration" title="Settings" description="Manage your account, preferences, and integration status." />

      <div className="grid gap-4 lg:grid-cols-2">
        <div className="panel p-5">
          <div className="mb-4 flex items-center gap-2">
            <UserCog size={16} className="text-accent-soft" />
            <p className="section-title">Account</p>
          </div>
          <div className="space-y-3">
            <div>
              <label className="label">Email</label>
              <input className="input opacity-70" value={user?.email || ""} disabled />
            </div>
            <div>
              <label className="label">Display name</label>
              <div className="flex gap-2">
                <input className="input" value={displayName} onChange={(event) => setDisplayName(event.target.value)} />
                <button className="btn-primary shrink-0" onClick={saveProfile} disabled={savingProfile}>
                  <Save size={15} /> {savingProfile ? "Saving…" : "Save"}
                </button>
              </div>
            </div>
          </div>
        </div>

        <div className="panel p-5">
          <div className="mb-4 flex items-center gap-2">
            <KeyRound size={16} className="text-amber" />
            <p className="section-title">Security</p>
          </div>
          <div className="space-y-3">
            <div>
              <label className="label">Current password</label>
              <input type="password" className="input" value={currentPassword} onChange={(event) => setCurrentPassword(event.target.value)} placeholder="••••••••" />
            </div>
            <div>
              <label className="label">New password</label>
              <div className="flex gap-2">
                <input type="password" className="input" value={newPassword} onChange={(event) => setNewPassword(event.target.value)} placeholder="At least 8 characters" />
                <button className="btn-primary shrink-0" onClick={savePassword} disabled={savingPassword}>
                  <Check size={15} /> {savingPassword ? "Updating…" : "Update"}
                </button>
              </div>
            </div>
            <p className="text-[11px] text-ink-500">Changing your password revokes all other active sessions.</p>
          </div>
        </div>

        <div className="panel p-5">
          <div className="mb-4 flex items-center gap-2">
            <SettingsIcon size={16} className="text-mint" />
            <p className="section-title">Preferences</p>
          </div>
          <div className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label className="label">Theme</label>
                <select className="input" value={theme} onChange={(event) => setTheme(event.target.value)}>
                  <option value="dark">Dark (default)</option>
                  <option value="light">Light (stored)</option>
                </select>
              </div>
              <div>
                <label className="label">Graph layout</label>
                <select className="input" value={layout} onChange={(event) => setLayout(event.target.value)}>
                  <option value="force">Force</option>
                  <option value="radial">Radial</option>
                  <option value="grid">Grid</option>
                  <option value="hierarchical">Concentric</option>
                </select>
              </div>
            </div>
            <div>
              <label className="label">Default graph node limit</label>
              <input
                type="range"
                min={25}
                max={500}
                step={25}
                value={graphLimit}
                onChange={(event) => setGraphLimit(Number(event.target.value))}
                className="w-full accent-accent"
              />
              <p className="text-[11px] text-ink-500">{graphLimit} nodes</p>
            </div>
            <button className="btn-primary w-full" onClick={savePreferences} disabled={savingPrefs}>
              <Save size={15} /> {savingPrefs ? "Saving…" : "Save preferences"}
            </button>
            <p className="text-[11px] text-ink-500">
              The app ships dark-first; the stored theme preference is reserved for future light-mode support.
            </p>
          </div>
        </div>

        <div className="panel p-5">
          <div className="mb-4 flex items-center gap-2">
            <Cpu size={16} className="text-sky" />
            <p className="section-title">System</p>
          </div>
          {!system ? (
            <LoadingBlock label="Reading configuration…" />
          ) : (
            <div className="space-y-2.5 text-xs">
              <Row icon={<Database size={12} />} label="Database" value={system.database} />
              <Row icon={<Network size={12} />} label="Graph store" value={system.graph_store === "neo4j" ? "Neo4j" : "SQL projection"} />
              <Row icon={<Waypoints size={12} />} label="Embeddings" value={`${system.embedding_provider} (${system.embedding_model})`} />
              <Row icon={<Sparkles size={12} />} label="LLM" value={system.llm_provider === "none" || system.llm_provider === "extractive" ? "Extractive fallback" : `${system.llm_provider} · ${system.llm_model}`} />
              <Row icon={<Cpu size={12} />} label="NLP" value={system.spacy_available ? "spaCy" : "Heuristic"} />
              <Row icon={<Database size={12} />} label="Workers" value={`${system.background_concurrency} concurrent`} />
              <div className="border-t border-white/[0.06] pt-2.5">
                <p className="mb-1.5 text-[10px] font-semibold uppercase tracking-wide text-ink-500">Features</p>
                <div className="flex flex-wrap gap-1.5">
                  {Object.entries(system.features).map(([key, enabled]) => (
                    <span
                      key={key}
                      className={`chip ${enabled ? "border-mint/30 text-mint" : "text-ink-500"}`}
                    >
                      {FEATURE_LABELS[key] ?? titleCase(key)}{" "}
                      {enabled ? (key === "sentence_transformers" ? "available" : "on") : "off"}
                    </span>
                  ))}
                </div>
              </div>
              <div className="flex items-center justify-between border-t border-white/[0.06] pt-2.5">
                <span className="text-ink-500">API health</span>
                <span className={`inline-flex items-center gap-1.5 font-semibold ${health?.status === "ok" ? "text-mint" : "text-rose"}`}>
                  <span className={`h-1.5 w-1.5 rounded-full ${health?.status === "ok" ? "bg-mint" : "bg-rose"}`} />
                  {health?.status || "unknown"}
                </span>
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="panel mt-4 flex flex-col items-start justify-between gap-3 p-5 sm:flex-row sm:items-center">
        <div>
          <p className="text-sm font-semibold text-white">Sign out</p>
          <p className="text-xs text-ink-500">End this session on this device.</p>
        </div>
        <button
          className="btn-danger"
          onClick={async () => {
            await logout();
            navigate("/login");
          }}
        >
          <LogOut size={15} /> Sign out
        </button>
      </div>
    </div>
  );
}

function Row({ icon, label, value }: { icon: React.ReactNode; label: string; value: string }) {
  return (
    <div className="flex items-center justify-between gap-2">
      <span className="flex items-center gap-1.5 text-ink-500">{icon}{label}</span>
      <span className="truncate text-right font-medium capitalize text-ink-200">{value}</span>
    </div>
  );
}
