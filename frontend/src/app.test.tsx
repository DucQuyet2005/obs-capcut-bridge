import { describe, expect, it } from "vitest";
import { routeTree } from "./routeTree";
describe("workflow routes", () => {
  it("defines dashboard and all workflow pages", () => {
    expect(routeTree.children).toHaveLength(2);
    expect(routeTree.children?.[1].children).toHaveLength(7);
  });
});
