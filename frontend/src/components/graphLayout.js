import dagre from "dagre";

export function graphNodeHeight(label, width, fontSize = 16) {
  const contentWidth = width - 48;
  const lineCount = String(label).split("\n").reduce(
    (total, line) => total + Math.max(1, Math.ceil((Array.from(line).length * fontSize) / contentWidth)),
    0,
  );
  return Math.max(75, lineCount * Math.ceil(fontSize * 1.25) + 24);
}

export function layoutGraphNodes(nodes, edges) {
  const graph = new dagre.graphlib.Graph();
  graph.setDefaultEdgeLabel(() => ({}));
  graph.setGraph({ rankdir: "TB", nodesep: 80, ranksep: 100, edgesep: 30 });

  nodes.forEach((node) => {
    graph.setNode(node.id, { width: node.style.width, height: node.style.height });
  });
  edges.forEach((edge) => graph.setEdge(edge.source, edge.target));
  dagre.layout(graph);

  return nodes.map((node) => {
    const position = graph.node(node.id);
    return {
      ...node,
      position: {
        x: position.x - node.style.width / 2,
        y: position.y - node.style.height / 2,
      },
    };
  });
}
