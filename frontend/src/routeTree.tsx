import { createRootRoute, createRoute, Outlet } from "@tanstack/react-router";
import { App } from "./app";
import { DockPage } from "./features/dock/DockPage";
import { RecordingsPanel } from "./features/recordings/RecordingsPanel";
import { TemplatesPage } from "./features/templates/TemplatesPage";
import { ExportsPage } from "./features/jobs/ExportsPage";
import { JobsPage } from "./features/jobs/JobsPage";
import { OverviewPage } from "./features/jobs/OverviewPage";
import { EditingPage } from "./features/jobs/EditingPage";
import { ExportFolderSettings } from "./features/settings/ExportFolderSettings";
const root = createRootRoute({ component: Outlet });
const admin = createRoute({
  getParentRoute: () => root,
  id: "admin",
  component: () => (
    <App>
      <Outlet />
    </App>
  ),
});
const dock = createRoute({
  getParentRoute: () => root,
  path: "/dock",
  component: DockPage,
});
const home = createRoute({
  getParentRoute: () => admin,
  path: "/",
  component: OverviewPage,
});
const recordings = createRoute({
  getParentRoute: () => admin,
  path: "/recordings",
  component: () => (
    <main>
      <h1>Recordings</h1>
      <RecordingsPanel />
    </main>
  ),
});
const templates = createRoute({
  getParentRoute: () => admin,
  path: "/templates",
  component: () => (
    <main>
      <h1>Templates</h1>
      <TemplatesPage />
    </main>
  ),
});
const editing = createRoute({
  getParentRoute: () => admin,
  path: "/editing",
  component: EditingPage,
});
const jobs = createRoute({
  getParentRoute: () => admin,
  path: "/jobs",
  component: JobsPage,
});
const exportsRoute = createRoute({
  getParentRoute: () => admin,
  path: "/exports",
  component: ExportsPage,
});
const settings = createRoute({
  getParentRoute: () => admin,
  path: "/settings",
  component: () => (
    <main>
      <h1>Settings</h1>
      <ExportFolderSettings />
    </main>
  ),
});
export const routeTree = root.addChildren([
  dock,
  admin.addChildren([home, recordings, templates, editing, jobs, exportsRoute, settings]),
]);
