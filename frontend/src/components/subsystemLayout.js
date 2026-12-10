export function createSubsystemGroupNodes(layoutedNodes, subsystems = []) {
  const nodeById = new Map(
    layoutedNodes.map((node) => [String(node.id), node]),
  );
  const memberParents = new Map();
  const subsystemNodes = [];

  subsystems.forEach((subsystem) => {
    const memberIds = [
      ...(subsystem.controller_ids || []),
      ...(subsystem.controlled_process_ids || []),
    ]
      .map(String)
      .filter((id) => nodeById.has(id) && !memberParents.has(id));
    const members = memberIds.map((id) => nodeById.get(id));
    if (members.length === 0) return;

    const paddingX = 28;
    const paddingTop = 42;
    const paddingBottom = 28;
    const left = Math.min(...members.map((node) => node.position.x)) - paddingX;
    const top = Math.min(...members.map((node) => node.position.y)) - paddingTop;
    const right = Math.max(
      ...members.map((node) => node.position.x + (node.style?.width || 210)),
    ) + paddingX;
    const bottom = Math.max(
      ...members.map((node) => node.position.y + (node.style?.height || 75)),
    ) + paddingBottom;
    const parentId = `subsystem-group-${subsystem.id}`;

    subsystemNodes.push({
      id: parentId,
      type: "subsystem",
      position: { x: left, y: top },
      data: {
        label: subsystem.name,
        nodeType: "subsystem",
      },
      style: {
        width: right - left,
        height: bottom - top,
        zIndex: -1,
      },
      selectable: false,
      draggable: false,
      connectable: false,
    });

    memberIds.forEach((memberId) => {
      memberParents.set(memberId, parentId);
    });
  });

  const groupedNodes = layoutedNodes.map((node) => {
    const parentId = memberParents.get(String(node.id));
    if (!parentId) return node;

    const parent = subsystemNodes.find((group) => group.id === parentId);
    return {
      ...node,
      parentNode: parentId,
      extent: "parent",
      position: {
        x: node.position.x - parent.position.x,
        y: node.position.y - parent.position.y,
      },
    };
  });

  return [...subsystemNodes, ...groupedNodes];
}