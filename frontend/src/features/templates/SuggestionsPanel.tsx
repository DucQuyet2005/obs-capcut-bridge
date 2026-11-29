import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import {
  acceptSuggestion,
  dismissSuggestion,
  getSuggestions,
  scanSuggestions,
  templateCoverUrl,
  type ApiError,
} from "../../services/api";
import type { TemplateSuggestion } from "../../types/api";

function errorText(error: Error): string {
  const apiError = error as ApiError;
  return apiError.code ? `${apiError.code}: ${apiError.detail ?? error.message}` : error.message;
}

export function suggestionHeadline(suggestion: TemplateSuggestion): string {
  const projects =
    suggestion.member_count > 1 ? ` used by ${suggestion.member_count} projects` : "";
  if (suggestion.kind === "new_version") {
    const percent = suggestion.similarity
      ? ` (${Math.round(suggestion.similarity * 100)}% similar)`
      : "";
    return `Variant of “${suggestion.matched_template_name ?? "a template"}”${percent}${projects}`;
  }
  return `New editing style detected${projects}`;
}

export function SuggestionItem({
  suggestion,
  compact = false,
  busy = false,
  onAccept,
  onDismiss,
}: {
  suggestion: TemplateSuggestion;
  compact?: boolean;
  busy?: boolean;
  onAccept: (name: string, setDefault: boolean) => void;
  onDismiss: () => void;
}) {
  const [name, setName] = useState(suggestion.draft_name);
  const [setDefault, setSetDefault] = useState(false);
  const isVersion = suggestion.kind === "new_version";
  return (
    <article className="template-library-item suggestion-item">
      {suggestion.cover_url && !compact && (
        <img
          className="template-cover"
          src={templateCoverUrl(suggestion.cover_url) ?? undefined}
          alt={`Cover for ${suggestion.draft_name}`}
        />
      )}
      <div className="template-library-copy">
        <strong>{suggestionHeadline(suggestion)}</strong>
        <p className="recording-meta">
          From project “{suggestion.draft_name}” · nothing is saved until you confirm
        </p>
        {!isVersion && (
          <label>
            Template name
            <input value={name} onChange={(event) => setName(event.target.value)} />
          </label>
        )}
        <label className="check-label">
          <input
            type="checkbox"
            checked={setDefault}
            onChange={(event) => setSetDefault(event.target.checked)}
          />
          Make default
        </label>
      </div>
      <div className="action-row">
        <button
          type="button"
          disabled={busy || (!isVersion && !name.trim())}
          onClick={() => onAccept(name.trim(), setDefault)}
        >
          {isVersion ? "Save as new version" : "Save as template"}
        </button>
        <button type="button" disabled={busy} onClick={onDismiss}>
          Dismiss
        </button>
      </div>
    </article>
  );
}

export function SuggestionsPanel({ compact = false }: { compact?: boolean }) {
  const client = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const query = useQuery({
    queryKey: ["template-suggestions"],
    queryFn: () => getSuggestions("pending"),
    refetchInterval: 10_000,
  });
  const refreshAll = async () => {
    await Promise.all([
      client.invalidateQueries({ queryKey: ["template-suggestions"] }),
      client.invalidateQueries({ queryKey: ["templates"] }),
    ]);
  };
  const scan = useMutation({
    mutationFn: scanSuggestions,
    onSuccess: refreshAll,
    onError: (e: Error) => setError(errorText(e)),
  });
  const accept = useMutation({
    mutationFn: (input: { id: number; name: string; setDefault: boolean }) =>
      acceptSuggestion(input.id, input.name || undefined, input.setDefault),
    onSuccess: async () => {
      setError(null);
      await refreshAll();
    },
    onError: (e: Error) => setError(errorText(e)),
  });
  const dismiss = useMutation({
    mutationFn: dismissSuggestion,
    onSuccess: async () => {
      setError(null);
      await refreshAll();
    },
    onError: (e: Error) => setError(errorText(e)),
  });
  const items = query.data?.items ?? [];
  if (compact && items.length === 0 && !query.isError) return null;
  const busy = accept.isPending || dismiss.isPending;
  return (
    <section className="template-card" aria-labelledby="suggestions-heading">
      <div className="template-heading-row">
        <h2 id="suggestions-heading">Detected styles</h2>
        {!compact && (
          <button type="button" onClick={() => scan.mutate()} disabled={scan.isPending}>
            {scan.isPending ? "Scanning…" : "Scan CapCut projects"}
          </button>
        )}
      </div>
      {query.isError && (
        <p className="inline-error" role="alert">
          {errorText(query.error)}
        </p>
      )}
      {!compact && !query.isPending && items.length === 0 && (
        <p className="muted">
          No new editing style detected. Edit a video in CapCut and save the project; it is analysed
          automatically and proposed here — never saved without your confirmation.
        </p>
      )}
      <div className="template-library-list">
        {items.map((item) => (
          <SuggestionItem
            key={item.id}
            suggestion={item}
            compact={compact}
            busy={busy}
            onAccept={(name, setDefault) => accept.mutate({ id: item.id, name, setDefault })}
            onDismiss={() => dismiss.mutate(item.id)}
          />
        ))}
      </div>
      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}
