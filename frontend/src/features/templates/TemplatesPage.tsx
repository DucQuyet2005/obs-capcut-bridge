import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState, type FormEvent } from "react";
import {
  deleteTemplate,
  captureTemplate,
  discoverTemplates,
  getCapCutStatus,
  getTemplate,
  getTemplates,
  importTemplate,
  refreshTemplate,
  setDefaultTemplate,
  templateCoverUrl,
  updateTemplateMapping,
  type ApiError,
} from "../../services/api";
import type { AudioRule, TemplateCandidate, TemplateMapping, VariableRule } from "../../types/api";
import { SuggestionsPanel } from "./SuggestionsPanel";
import { templateStatusClass, templateStatusLabels } from "./status";

function errorText(error: Error): string {
  const apiError = error as ApiError;
  return apiError.code ? `${apiError.code}: ${apiError.detail ?? error.message}` : error.message;
}

function summaryText(template: {
  analysis_summary: {
    main_video?: { speed?: number | null } | null;
    fps?: number | null;
    duration_us?: number | null;
    title_pattern?: string | null;
  };
}) {
  const {
    fps,
    duration_us: duration,
    title_pattern: pattern,
    main_video: video,
  } = template.analysis_summary;
  const parts = [
    pattern ? `Title: ${pattern}` : null,
    video?.speed ? `${video.speed}× speed` : null,
    fps ? `${fps} fps` : null,
    duration ? `${(duration / 1_000_000).toFixed(1)} sec` : null,
  ].filter(Boolean);
  return parts.join(" · ") || "No timeline summary available.";
}

export function MappingEditor({
  mapping,
  saving = false,
  onSave,
  error,
}: {
  mapping: TemplateMapping;
  saving?: boolean;
  onSave: (mapping: TemplateMapping) => void;
  error?: string | null;
}) {
  const [form, setForm] = useState(mapping);
  useEffect(() => setForm(mapping), [mapping]);
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onSave(form);
  }
  return (
    <form className="template-mapping" onSubmit={submit} aria-label="Template mapping">
      <fieldset className="mapping-group">
        <legend>Variables (text that changes per video)</legend>
        {form.variables.length === 0 && <p className="muted">No variable text in this template.</p>}
        {form.variables.map((rule, index) => (
          <div className="mapping-rule" key={`variable-${index}`}>
            <label>
              Variable pattern
              <input
                value={rule.pattern}
                onChange={(event) =>
                  setForm({
                    ...form,
                    variables: form.variables.map((item, i) =>
                      i === index ? { ...item, pattern: event.target.value } : item,
                    ),
                  })
                }
              />
            </label>
            <label>
              Variable source
              <select
                value={rule.source}
                onChange={(event) =>
                  setForm({
                    ...form,
                    variables: form.variables.map((item, i) =>
                      i === index
                        ? { ...item, source: event.target.value as VariableRule["source"] }
                        : item,
                    ),
                  })
                }
              >
                <option value="auto_increment">Auto increment</option>
                <option value="manual">Manual</option>
                <option value="filename">Video file name</option>
                <option value="date">Recording date</option>
                <option value="keep">Keep as in template</option>
              </select>
            </label>
            <label className="check-label">
              <input
                type="checkbox"
                checked={rule.keep_other_lines}
                onChange={(event) =>
                  setForm({
                    ...form,
                    variables: form.variables.map((item, i) =>
                      i === index ? { ...item, keep_other_lines: event.target.checked } : item,
                    ),
                  })
                }
              />
              Keep other lines of this text
            </label>
          </div>
        ))}
      </fieldset>
      <fieldset className="mapping-group">
        <legend>Audio</legend>
        {form.audio.length === 0 && <p className="muted">No audio track in this template.</p>}
        {form.audio.map((rule, index) => (
          <label key={`audio-${index}`}>
            Audio policy
            <select
              value={rule.policy}
              onChange={(event) =>
                setForm({
                  ...form,
                  audio: form.audio.map((item, i) =>
                    i === index
                      ? { ...item, policy: event.target.value as AudioRule["policy"] }
                      : item,
                  ),
                })
              }
            >
              <option value="trim">Fit video length (trim or repeat if short)</option>
              <option value="loop">Loop</option>
              <option value="stop">Stop when it ends</option>
              <option value="keep">Keep as in template</option>
            </select>
          </label>
        ))}
      </fieldset>
      <label>
        Fit to template
        <select
          value={form.fit_to_template.policy}
          onChange={(event) =>
            setForm({
              ...form,
              fit_to_template: {
                policy: event.target.value as TemplateMapping["fit_to_template"]["policy"],
              },
            })
          }
        >
          <option value="fail">Fail</option>
          <option value="trim">Trim</option>
          <option value="speed_adjust">Speed adjust</option>
        </select>
      </label>
      <label>
        Export resolution
        <input
          value={form.export.resolution}
          onChange={(event) =>
            setForm({ ...form, export: { ...form.export, resolution: event.target.value } })
          }
        />
      </label>
      <label>
        Export fps
        <input
          type="number"
          min="0.1"
          step="0.1"
          value={form.export.fps}
          onChange={(event) =>
            setForm({ ...form, export: { ...form.export, fps: Number(event.target.value) } })
          }
        />
      </label>
      <label>
        Output directory
        <input
          value={form.export.output_dir ?? ""}
          onChange={(event) =>
            setForm({ ...form, export: { ...form.export, output_dir: event.target.value || null } })
          }
          placeholder="Default output folder"
        />
      </label>
      {error && (
        <p className="inline-error" role="alert">
          {error}
        </p>
      )}
      <button type="submit" disabled={saving}>
        {saving ? "Saving…" : "Save mapping"}
      </button>
    </form>
  );
}

export function TemplatesPage() {
  const client = useQueryClient();
  const capcut = useQuery({ queryKey: ["capcut-status"], queryFn: getCapCutStatus });
  const templates = useQuery({ queryKey: ["templates"], queryFn: getTemplates });
  const discover = useMutation({ mutationFn: discoverTemplates });
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const detail = useQuery({
    queryKey: ["template", selectedId],
    queryFn: () => getTemplate(selectedId!),
    enabled: Boolean(selectedId),
  });
  const [mappingError, setMappingError] = useState<string | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [captureCandidate, setCaptureCandidate] = useState<TemplateCandidate | null>(null);
  const [captureName, setCaptureName] = useState("");
  const [captureLabels, setCaptureLabels] = useState<Record<string, string>>({});
  const [captureMusicPolicy, setCaptureMusicPolicy] = useState<AudioRule["policy"]>("trim");
  const [captureDefault, setCaptureDefault] = useState(false);
  const [captureError, setCaptureError] = useState<string | null>(null);
  const mapping = useMutation({
    mutationFn: (value: TemplateMapping) => updateTemplateMapping(selectedId!, value),
    onSuccess: async () => {
      setMappingError(null);
      await Promise.all([
        client.invalidateQueries({ queryKey: ["template", selectedId] }),
        client.invalidateQueries({ queryKey: ["templates"] }),
      ]);
    },
    onError: (error: Error) => setMappingError(errorText(error)),
  });
  const refresh = useMutation({
    mutationFn: refreshTemplate,
    onSuccess: async (item) => {
      await client.invalidateQueries({ queryKey: ["templates"] });
      setSelectedId(item.id);
      await client.invalidateQueries({ queryKey: ["template", item.id] });
    },
    onError: (error: Error) => setActionError(errorText(error)),
  });
  const remove = useMutation({
    mutationFn: deleteTemplate,
    onSuccess: async () => {
      setSelectedId(null);
      await client.invalidateQueries({ queryKey: ["templates"] });
    },
    onError: (error: Error) => setActionError(errorText(error)),
  });
  const makeDefault = useMutation({
    mutationFn: setDefaultTemplate,
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["templates"] });
    },
    onError: (error: Error) => setActionError(errorText(error)),
  });
  const add = useMutation({
    mutationFn: ({ path, latest }: { path?: string; latest?: boolean }) =>
      importTemplate(path ?? "", undefined, latest),
    onSuccess: async (item) => {
      await client.invalidateQueries({ queryKey: ["templates"] });
      setSelectedId(item.id);
    },
    onError: (error: Error) => setActionError(errorText(error)),
  });
  const capture = useMutation({
    mutationFn: ({
      candidate,
      name,
      mapping,
      setDefault,
    }: {
      candidate: TemplateCandidate;
      name: string;
      mapping: TemplateMapping;
      setDefault: boolean;
    }) => captureTemplate(candidate.path, name, mapping, setDefault),
    onSuccess: async (item) => {
      setCaptureError(null);
      setCaptureCandidate(null);
      setSelectedId(item.id);
      await Promise.all([
        client.invalidateQueries({ queryKey: ["templates"] }),
        client.invalidateQueries({ queryKey: ["template", item.id] }),
      ]);
    },
    onError: (error: Error) => setCaptureError(errorText(error)),
  });

  function confirmDelete(id: string, name: string) {
    if (
      window.confirm(`Delete library entry “${name}”? The original CapCut project is NOT deleted.`)
    )
      remove.mutate(id);
  }
  function refreshOne(id: string) {
    setActionError(null);
    refresh.mutate(id);
  }

  return (
    <div className="templates-page">
      <section className="template-card" aria-labelledby="capcut-status-heading">
        <h2 id="capcut-status-heading">CapCut status</h2>
        {capcut.isPending ? (
          <p className="muted">Checking CapCut…</p>
        ) : capcut.isError ? (
          <p className="inline-error" role="alert">
            {errorText(capcut.error)}
          </p>
        ) : (
          <>
            <p>
              <strong>{capcut.data.installed ? "Installed" : "CapCut unavailable"}</strong>
              {capcut.data.version
                ? ` · ${capcut.data.version}`
                : " · CapCut was not detected on this system."}
            </p>
            <dl className="template-status-details">
              <dt>Drafts root</dt>
              <dd>{capcut.data.drafts_root || "Unavailable"}</dd>
              <dt>Draft count</dt>
              <dd>{capcut.data.draft_count}</dd>
            </dl>
            {!capcut.data.installed && (
              <p className="inline-warning">
                CapCut integration is unavailable. Install or configure CapCut to discover projects.
              </p>
            )}
          </>
        )}
      </section>

      <SuggestionsPanel />

      <section className="template-card" aria-labelledby="library-heading">
        <div className="template-heading-row">
          <h2 id="library-heading">Template library</h2>
          <button type="button" onClick={() => void templates.refetch()}>
            Refresh list
          </button>
        </div>
        {templates.isPending && <p className="muted">Loading templates…</p>}
        {templates.isError && (
          <p className="inline-error" role="alert">
            {errorText(templates.error)}
          </p>
        )}
        {templates.data?.items.length === 0 && <p className="muted">No templates imported yet.</p>}
        <div className="template-library-list">
          {templates.data?.items.map((item) => (
            <article className="template-library-item" key={item.id}>
              {item.cover_url && (
                <img
                  className="template-cover"
                  src={templateCoverUrl(item.cover_url) ?? undefined}
                  alt={`Cover for ${item.name}`}
                />
              )}
              <div className="template-library-copy">
                <button
                  type="button"
                  className="template-name-button"
                  onClick={() => setSelectedId(item.id)}
                >
                  {item.name}
                </button>
                {item.is_default && <span className="badge">Default</span>}
                {item.follow_latest && <span className="muted">Latest project</span>}
                <span className={templateStatusClass(item.status)}>
                  {templateStatusLabels[item.status]}
                </span>
                <p className="recording-meta">
                  Version {item.version} · {summaryText(item)}
                </p>
                {item.warnings.map((warning, i) => (
                  <p className="inline-warning" key={`${warning.code}-${i}`}>
                    {warning.code}
                    {warning.detail ? `: ${String(warning.detail)}` : ""}
                  </p>
                ))}
              </div>
              <div className="action-row">
                {!item.is_default && (
                  <button
                    type="button"
                    onClick={() => makeDefault.mutate(item.id)}
                    disabled={makeDefault.isPending}
                  >
                    Set as default
                  </button>
                )}
                <button
                  type="button"
                  onClick={() => refreshOne(item.id)}
                  disabled={refresh.isPending}
                >
                  Refresh
                </button>
                <button
                  type="button"
                  onClick={() => confirmDelete(item.id, item.name)}
                  disabled={remove.isPending}
                >
                  Delete
                </button>
              </div>
            </article>
          ))}
        </div>
        {actionError && (
          <p className="inline-error" role="alert">
            {actionError}
          </p>
        )}
      </section>

      <section className="template-card" aria-labelledby="discover-heading">
        <h2 id="discover-heading">Discover CapCut projects</h2>
        <button
          type="button"
          onClick={() => {
            setActionError(null);
            discover.mutate();
          }}
          disabled={discover.isPending}
        >
          {discover.isPending ? "Discovering…" : "Discover CapCut projects"}
        </button>
        {discover.isError && (
          <p className="inline-error" role="alert">
            {errorText(discover.error)}
          </p>
        )}
        {discover.data?.status === "unavailable" && (
          <p className="inline-warning">
            Projects unavailable:{" "}
            {discover.data.reason ?? "CapCut drafts folder could not be read."}
          </p>
        )}
        {discover.data?.items.length === 0 && (
          <p className="muted">No new CapCut projects found.</p>
        )}
        <div className="template-library-list">
          {discover.data?.items.map((item) => (
            <article className="template-library-item" key={item.path}>
              <div className="template-library-copy">
                <strong>{item.name}</strong>
                <span className={templateStatusClass(item.status)}>
                  {templateStatusLabels[item.status]}
                </span>
                <p className="recording-meta">
                  Modified {new Date(item.modified_at).toLocaleString()}
                </p>
                {item.warnings.map((warning, i) => (
                  <p className="inline-warning" key={`${warning.code}-${i}`}>
                    {warning.code}
                  </p>
                ))}
                {!item.importable && (
                  <p className="inline-warning">Empty project; cannot be imported.</p>
                )}
                {item.importable && (
                  <button
                    type="button"
                    disabled={capture.isPending}
                    onClick={() => {
                      const textSlots = item.slots.filter((slot) => slot.role === "title_text");
                      setCaptureCandidate(item);
                      setCaptureName(item.name);
                      setCaptureLabels(
                        Object.fromEntries(
                          textSlots.map((slot, index) => [
                            slot.material_id ?? `slot-${index}`,
                            index === 0 ? "Lesson text" : `Text ${index + 1}`,
                          ]),
                        ),
                      );
                      setCaptureError(null);
                      window.setTimeout(() => {
                        document
                          .querySelector<HTMLElement>('[aria-label="Save reusable template"]')
                          ?.scrollIntoView({ behavior: "smooth", block: "center" });
                      }, 0);
                    }}
                  >
                    Save as reusable template
                  </button>
                )}
              </div>
              <button
                type="button"
                disabled={!item.importable || add.isPending}
                onClick={() => {
                  setActionError(null);
                  add.mutate({ path: item.path });
                }}
              >
                Import
              </button>
            </article>
          ))}
        </div>
        {captureCandidate && (
          <form
            className="template-mapping"
            aria-label="Save reusable template"
            onSubmit={(event) => {
              event.preventDefault();
              const video = captureCandidate.slots.find((slot) => slot.role === "main_video");
              if (!video?.material_id) {
                setCaptureError("The selected project has no identifiable main video slot.");
                return;
              }
              const videoDetail = (video.detail ?? {}) as { speed?: number | null };
              const audioRules: AudioRule[] = captureCandidate.slots
                .filter(
                  (slot) => slot.role === "background_music" || slot.role === "original_audio",
                )
                .flatMap((slot) =>
                  slot.material_id
                    ? [
                        {
                          slot_id: slot.material_id,
                          policy: slot.role === "background_music" ? captureMusicPolicy : "keep",
                          trim_to_video: slot.role === "background_music",
                        },
                      ]
                    : [],
                );
              const mapping: TemplateMapping = {
                main_video: {
                  replace: true,
                  slot_id: video.material_id,
                  use_entire_source: true,
                  speed: videoDetail.speed ?? null,
                },
                variables: captureCandidate.slots
                  .filter((slot) => slot.role === "title_text" && slot.material_id)
                  .map((slot, index) => ({
                    slot_id: slot.material_id!,
                    label: captureLabels[slot.material_id!] || `Text ${index + 1}`,
                    kind: "text",
                    pattern: "{text}",
                    source: "manual",
                    keep_other_lines: true,
                    max_chars: 80,
                  })),
                audio: audioRules,
                duration: { policy: "follow_source" },
                fit_to_template: { policy: "trim" },
                export: { resolution: "1920x1080", fps: 30, output_dir: null },
              };
              capture.mutate({
                candidate: captureCandidate,
                name: captureName.trim(),
                mapping,
                setDefault: captureDefault,
              });
            }}
          >
            <h3>Save “{captureCandidate.name}” as a reusable template</h3>
            <label>
              Template name
              <input
                required
                maxLength={512}
                value={captureName}
                onChange={(event) => setCaptureName(event.target.value)}
              />
            </label>
            <p className="muted">
              The whole new video will replace the sample video. The saved project is a copy.
            </p>
            {captureCandidate.slots
              .filter((slot) => slot.role === "title_text" && slot.material_id)
              .map((slot, index) => (
                <label key={slot.material_id}>
                  Text field {index + 1} label
                  <input
                    required
                    value={captureLabels[slot.material_id!] ?? ""}
                    onChange={(event) =>
                      setCaptureLabels({
                        ...captureLabels,
                        [slot.material_id!]: event.target.value,
                      })
                    }
                  />
                </label>
              ))}
            {captureCandidate.slots.some((slot) => slot.role === "background_music") && (
              <label>
                Background music when the new video is longer
                <select
                  value={captureMusicPolicy}
                  onChange={(event) =>
                    setCaptureMusicPolicy(event.target.value as AudioRule["policy"])
                  }
                >
                  <option value="trim">Fit video length (repeat if the music is short)</option>
                  <option value="loop">Loop the music until the video ends</option>
                  <option value="stop">Stop music when it ends</option>
                </select>
              </label>
            )}
            <label className="check-label">
              <input
                type="checkbox"
                checked={captureDefault}
                onChange={(event) => setCaptureDefault(event.target.checked)}
              />
              Use as default template
            </label>
            {captureError && (
              <p className="inline-error" role="alert">
                {captureError}
              </p>
            )}
            <div className="action-row">
              <button type="submit" disabled={capture.isPending || !captureName.trim()}>
                {capture.isPending ? "Saving copy…" : "Save template"}
              </button>
              <button
                type="button"
                onClick={() => setCaptureCandidate(null)}
                disabled={capture.isPending}
              >
                Cancel
              </button>
            </div>
            <p className="inline-warning">
              Apply/render compatibility has not been verified on a CapCut clone yet.
            </p>
          </form>
        )}
        <button
          type="button"
          className="latest-import"
          disabled={add.isPending}
          onClick={() => {
            setActionError(null);
            add.mutate({ latest: true });
          }}
        >
          Use latest project as template
        </button>
      </section>

      {detail.data && (
        <section className="template-card" aria-labelledby="detail-heading">
          <h2 id="detail-heading">Template details: {detail.data.name}</h2>
          <h3>Mapping</h3>
          <MappingEditor
            mapping={detail.data.mapping}
            saving={mapping.isPending}
            error={mappingError}
            onSave={(value) => mapping.mutate(value)}
          />
          <h3>Analyzed slots</h3>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Role</th>
                  <th>Confidence</th>
                  <th>Detail</th>
                </tr>
              </thead>
              <tbody>
                {detail.data.analysis.slots.map((slot, i) => (
                  <tr key={`${slot.role}-${i}`}>
                    <td>{slot.role}</td>
                    <td>{Math.round(slot.confidence * 100)}%</td>
                    <td>
                      {typeof slot.detail === "string" ? slot.detail : JSON.stringify(slot.detail)}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
