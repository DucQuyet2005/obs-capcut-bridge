import { useQuery } from "@tanstack/react-query";
import { getTemplates } from "../../services/api";
import { TemplatePicker } from "../dock/DockPage";

export function EditingPage() {
  const templatesQuery = useQuery({ queryKey: ["templates"], queryFn: getTemplates });
  return (
    <main className="workspace-page">
      <div className="page-heading-row">
        <div>
          <h1>Edit video</h1>
          <p>Choose a ready recording, reusable CapCut template, and the text for this video.</p>
        </div>
      </div>
      <section className="editing-workspace" aria-label="Start an editing job">
        <TemplatePicker
          templates={templatesQuery.data?.items ?? []}
          loading={templatesQuery.isPending}
          failed={templatesQuery.isError}
        />
      </section>
    </main>
  );
}
