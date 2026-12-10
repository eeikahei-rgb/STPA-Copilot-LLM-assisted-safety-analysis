import assert from "node:assert/strict";
import test from "node:test";
import { graphNodeHeight, layoutGraphNodes } from "./graphLayout.js";

test("layout separates feedback labels and actions with long names", () => {
  const specs = [
    ["controller", "Driver", 190, 16],
    ["action", "A long control action label that wraps across multiple lines", 210, 16],
    ["process", "Braking system", 190, 16],
    ["feedback", "Vehicle speed and visual feedback", 320, 14],
    ["feedback-2", "Wheel speed", 160, 14],
  ];
  const nodes = specs.map(([id, label, width, fontSize]) => ({
    id,
    style: { width, height: graphNodeHeight(label, width, fontSize) },
  }));
  const layouted = layoutGraphNodes(nodes, [
    { source: "controller", target: "action" },
    { source: "action", target: "process" },
    { source: "controller", target: "feedback" },
    { source: "feedback", target: "process" },
    { source: "controller", target: "feedback-2" },
    { source: "feedback-2", target: "process" },
  ]);

  assert.ok(nodes[1].style.height > 75);
  for (const [index, first] of layouted.entries()) {
    for (const second of layouted.slice(index + 1)) {
      const overlap =
        first.position.x < second.position.x + second.style.width &&
        first.position.x + first.style.width > second.position.x &&
        first.position.y < second.position.y + second.style.height &&
        first.position.y + first.style.height > second.position.y;
      assert.equal(overlap, false, `${first.id} overlaps ${second.id}`);
    }
  }
});
