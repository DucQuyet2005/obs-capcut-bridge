import { createRootRoute, createRoute, Outlet } from "@tanstack/react-router";
import { App } from "./app";
import { DockPage } from "./features/dock/DockPage";
import { RecordingsPanel } from "./features/recordings/RecordingsPanel";
import { TemplatesPage } from "./features/templates/TemplatesPage";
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
  component: () => (
    <main>
      <h1>Dashboard</h1>
      <p>
        A local handoff from OBS recordings to CapCut Desktop. Choose a template and continue
        editing there.
      </p>
    </main>
  ),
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
  component: () => (
    <main>
      <h1>Edit Video</h1>
      <p>Select a recording and template to prepare an editing job.</p>
    </main>
  ),
});
const jobs = createRoute({
  getParentRoute: () => admin,
  path: "/jobs",
  component: () => (
    <main>
      <h1>Editing jobs</h1>
      <p>No editing jobs yet.</p>
    </main>
  ),
});
const exportsRoute = createRoute({
  getParentRoute: () => admin,
  path: "/exports",
  component: () => (
    <main>
      <h1>Exports</h1>
      <p>Verified exports appear here.</p>
    </main>
  ),
});
const settings = createRoute({
  getParentRoute: () => admin,
  path: "/settings",
  component: () => (
    <main>
      <h1>Settings</h1>
      <p>Configure local OBS and storage settings.</p>
    </main>
  ),
});
export const routeTree = root.addChildren([
  dock,
  admin.addChildren([home, recordings, templates, editing, jobs, exportsRoute, settings]),
]);
