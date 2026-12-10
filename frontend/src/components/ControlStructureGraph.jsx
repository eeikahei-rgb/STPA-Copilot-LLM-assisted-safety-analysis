import { useState, useMemo, useEffect, useRef } from "react";
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  Handle,      
  Position,    
} from "reactflow";

import "reactflow/dist/style.css";
import ControlActionUcaPanel from "./ControlActionUcaPanel";
import { createSubsystemGroupNodes } from "./subsystemLayout";
import { graphNodeHeight, layoutGraphNodes } from "./graphLayout";

// --- 1. OPTIMIZED STPA NODE ARCHITECTURE WITH SPATIALLY SEPARATED TARGET HOOKS ---
const STPANode = ({ data }) => {
  return (
    <div 
      className="flex items-center justify-center text-center select-none w-full h-full"
      style={{
        ...data.style,
        width: "100%",
        height: "100%",
        boxSizing: "border-box",
      }}
    >
      {/* Spatially Distributed Top Target Ports to prevent vertical line stacking.
        By splitting target handles into left-heavy and right-heavy lanes,
        incoming paths drop straight into unique slots rather than merging over the middle axis.
      */}
      <Handle type="target" position={Position.Top} id="top" style={{ left: '50%', background: '#94A3B8', opacity: data.nodeType === "feedback" ? 0 : 1 }} />
      <Handle type="target" position={Position.Top} id="top-offset-left-1" style={{ left: '15%', opacity: 0 }} />
      <Handle type="target" position={Position.Top} id="top-offset-left-2" style={{ left: '30%', opacity: 0 }} />
      <Handle type="target" position={Position.Top} id="top-offset-right-1" style={{ left: '70%', opacity: 0 }} />
      <Handle type="target" position={Position.Top} id="top-offset-right-2" style={{ left: '85%', opacity: 0 }} />

      {/* Spatially Distributed Bottom Source Ports */}
      <Handle type="source" position={Position.Bottom} id="bottom" style={{ left: '50%', background: '#94A3B8', opacity: data.nodeType === "feedback" ? 0 : 1 }} />
      <Handle type="source" position={Position.Bottom} id="bottom-offset-left-1" style={{ left: '15%', opacity: 0 }} />
      <Handle type="source" position={Position.Bottom} id="bottom-offset-left-2" style={{ left: '30%', opacity: 0 }} />
      <Handle type="source" position={Position.Bottom} id="bottom-offset-right-1" style={{ left: '70%', opacity: 0 }} />
      <Handle type="source" position={Position.Bottom} id="bottom-offset-right-2" style={{ left: '85%', opacity: 0 }} />
      
      {/* Lateral Feedback Ports (Left) */}
      <Handle type="source" position={Position.Left} id="left-src-0" style={{ top: '25%', opacity: 0 }} />
      <Handle type="source" position={Position.Left} id="left-src-1" style={{ top: '50%', opacity: 0 }} />
      <Handle type="source" position={Position.Left} id="left-src-2" style={{ top: '75%', opacity: 0 }} />
      <Handle type="target" position={Position.Left} id="left-tgt-0" style={{ top: '25%', opacity: 0 }} />
      <Handle type="target" position={Position.Left} id="left-tgt-1" style={{ top: '50%', opacity: 0 }} />
      <Handle type="target" position={Position.Left} id="left-tgt-2" style={{ top: '75%', opacity: 0 }} />

      {/* Lateral Feedback Ports (Right) */}
      <Handle type="source" position={Position.Right} id="right-src-0" style={{ top: '25%', opacity: 0 }} />
      <Handle type="source" position={Position.Right} id="right-src-1" style={{ top: '50%', opacity: 0 }} />
      <Handle type="source" position={Position.Right} id="right-src-2" style={{ top: '75%', opacity: 0 }} />
      <Handle type="target" position={Position.Right} id="right-tgt-0" style={{ top: '25%', opacity: 0 }} />
      <Handle type="target" position={Position.Right} id="right-tgt-1" style={{ top: '50%', opacity: 0 }} />
      <Handle type="target" position={Position.Right} id="right-tgt-2" style={{ top: '75%', opacity: 0 }} />

      <span className="px-3 font-semibold break-words leading-tight">{data.label}</span>
    </div>
  );
};

const SubsystemNode = ({ data }) => (
  <div className="relative h-full w-full rounded-2xl border-2 border-dashed border-slate-500 bg-slate-200/50">
    <span className="absolute left-4 top-2 text-xs font-semibold text-slate-700">
      {data.label}
    </span>
  </div>
);

export default function ControlStructureGraph({
  report,
  onGenerateUcas,
  generatingActionId = null,
  generationError = "",
}) {
  const [selectedNode, setSelectedNode] = useState(null);
  const flowInstance = useRef(null);
  const containerRef = useRef(null);
  const nodeTypes = useMemo(
    () => ({ stpa: STPANode, subsystem: SubsystemNode }),
    [],
  );

  const { baseNodes, baseEdges } = useMemo(() => {
    const controllers = report?.control_structure?.controllers || [];
    const processes = report?.control_structure?.controlled_processes || [];
    const controlActions = report?.control_structure?.control_actions || [];

    // Map Controllers
    const controllerNodes = controllers.map((node) => ({
      id: node.id,
      position: { x: 0, y: 0 },
      type: "stpa",
      data: {
        label:
          node.name ||
          node.controller_name ||
          "Controller",

        nodeType: "controller",
        item: node,
      },
      style: {
        background: "#BDE3F1",
        border: "2px solid #183746",
        borderRadius: "5px",
        padding: "10px",
        width: 190,
        fontWeight: 600,
        fontSize: 16,
      },
    }));

    // Map Processes
    const processNodes = processes.map((node) => ({
      id: node.id,
      position: { x: 0, y: 0 },
      type: "stpa",
      data: {
        label: 
        node.name || 
        node.process_name ||
        "Process",
        nodeType: "controlled_process",
        item: node,
      },
      style: {
        background: "#94DBA6",
        border: "2px solid #183746",
        borderRadius: "5px",
        padding: "10px",
        width: 190,
        fontWeight: 600,
        fontSize: 16,
      },
    }));

    // Map Intermediary Control Action Boundary Boxes
    const actionNodes = controlActions.map((action) => ({
      id: action.id,
      type: "stpa",
      position: { x: 0, y: 0 },
      data: {
        label:
          action.name ||
          action.control_action_name ||
          "Control Action",

        nodeType: "control_action",
        item: action,
      },
      style: {
        background: "#F2B5C9",
        border: "2px solid #183746",
        borderRadius: "5px",
        padding: "8px",
        width: 210,
        fontWeight: 500,
        fontSize: 16,
      },
    }));

    const rawNodes = [...controllerNodes, ...processNodes, ...actionNodes].map(
      (node) => ({
        ...node,
        style: {
          ...node.style,
          boxSizing: "border-box",
          height: graphNodeHeight(node.data.label, node.style.width),
        },
      }),
    );

    // Array handles collection to spread out target slots dynamically
    const leftSourcePool = ["bottom-offset-left-2", "bottom-offset-left-1"];
    const rightSourcePool = ["bottom-offset-right-1", "bottom-offset-right-2"];
    const leftTargetPool = ["top-offset-left-2", "top-offset-left-1"];
    const rightTargetPool = ["top-offset-right-1", "top-offset-right-2"];

    // Compute Non-Overlapping Downward Control Action Paths
    const caEdges = controlActions.flatMap((action, index) => {
      const source = action.source_controller || action.source || action.controller_id;
      const target =
        action.target_id ||
        action.target_controller_id ||
        action.target_process_id ||
        action.target_process ||
        action.target;

      if (!source || !target) return [];

      // Determine lane distribution strictly on odd/even sequence pools
      const sourceHandleIdx = index % 2 === 0 ? leftSourcePool[index % 2] : rightSourcePool[index % 2];
      const targetHandleIdx = index % 2 === 0 ? leftTargetPool[index % 2] : rightTargetPool[index % 2];

      return [
        {
          id: `ca-in-${index}`,
          source: source,
          sourceHandle: sourceHandleIdx, 
          target: action.id,
          targetHandle: "top", // Drops into the action block top-center
          type: "smoothstep",
          pathOptions: { borderRadius: 12 }, // Keeps angles rounded, forcing independent layout path tracks
          animated: true,
          style: { stroke: "#334155", strokeWidth: 1.5 },
          markerEnd: { type: "arrowclosed", color: "#334155" },
        },
        {
          id: `ca-out-${index}`,
          source: action.id,
          sourceHandle: "bottom", // Flows from the action block bottom-center
          target: target,
          targetHandle: targetHandleIdx, 
          type: "smoothstep",
          pathOptions: { borderRadius: 12 },
          animated: true,
          style: { stroke: "#334155", strokeWidth: 1.5 },
          markerEnd: { type: "arrowclosed", color: "#334155" },
        },
      ];
    });

    // Compute Upward Feedback Loop Side Tracks
    const feedbackEdges = report?.control_structure?.feedback || [];
    const feedbackNodes = [];
    const feedbackLayoutEdges = [];
    const controllerIds = new Set(controllers.map((controller) => String(controller.id)));
    const processIds = new Set(processes.map((process) => String(process.id)));
    const knownNodeIds = new Set(rawNodes.map((node) => String(node.id)));
    const fbEdges = feedbackEdges
      .map((fb, index) => {
        const source = fb.source_id || fb.source || fb.source_process; 
        const target = fb.target_controller || fb.target;

        if (!source || !target || !knownNodeIds.has(String(source)) || !knownNodeIds.has(String(target))) return null;

        const side = index % 2 === 0 ? "left" : "right";
        const slot = Math.floor(index / 2) % 3;
        const label = fb.name || "feedback";
        let labelId = `feedback-label-${index}`;
        while (knownNodeIds.has(labelId)) labelId += "-";
        knownNodeIds.add(labelId);
        const labelWidth = Math.min(320, Math.max(100, Array.from(label).length * 14 + 20));
        feedbackNodes.push({
          id: labelId,
          type: "stpa",
          position: { x: 0, y: 0 },
          data: { label, nodeType: "feedback" },
          style: {
            width: labelWidth,
            height: graphNodeHeight(label, labelWidth, 14),
            boxSizing: "border-box",
            fontSize: 14,
            color: "#183746",
            background: "#E7E7E7",
            border: "2px solid #183746",
            borderRadius: 4,
            pointerEvents: "none",
          },
          selectable: false,
          draggable: false,
          connectable: false,
        });
        if (processIds.has(String(source)) && controllerIds.has(String(target))) {
          feedbackLayoutEdges.push(
            { source: target, target: labelId },
            { source: labelId, target: source },
          );
        }

        const edgeStyle = {
          type: "smoothstep",
          pathOptions: { borderRadius: 16 },
          style: { stroke: "#7C3AED", strokeWidth: 2, strokeDasharray: "5 4" },
          logicalSource: source,
          logicalTarget: target,
        };
        return [{
          ...edgeStyle,
          id: `fb-in-${index}`,
          source: source,
          sourceHandle: `${side}-src-${slot}`,
          target: labelId,
          targetHandle: `${side}-tgt-${slot}`,
        }, {
          ...edgeStyle,
          id: fb.id || `fb-out-${index}`,
          source: labelId,
          sourceHandle: `${side}-src-${slot}`,
          target: target,
          targetHandle: `${side}-tgt-${slot}`,
          markerEnd: { type: "arrowclosed", color: "#7C3AED" },
        }];
      })
      .filter(Boolean)
      .flat();

    const rawEdges = [...caEdges, ...fbEdges];

    const processControllerEdges = processes.flatMap((process) => {
      const sourceControllerIds = Array.isArray(process.source_controller_id)
        ? process.source_controller_id
        : process.source_controller_id
          ? [process.source_controller_id]
          : [];

      return sourceControllerIds
        .filter((controllerId) => controllerIds.has(String(controllerId)))
        .map((controllerId) => ({
          source: String(controllerId),
          target: String(process.id),
        }));
    });
    const layoutEdges = [
      ...caEdges,
      ...processControllerEdges,
      ...feedbackLayoutEdges,
    ];

    const allNodes = [...rawNodes, ...feedbackNodes];
    const layoutedNodes = layoutGraphNodes(allNodes, layoutEdges);

    const groupedNodes = createSubsystemGroupNodes(
      layoutedNodes,
      report?.control_structure?.subsystems || [],
    );

    return {
      baseNodes: groupedNodes,
      baseEdges: rawEdges,
    };
  }, [report]);

  useEffect(() => {
    if (!flowInstance.current || baseNodes.length === 0) return;
    let timer;
    const refit = () => {
      clearTimeout(timer);
      timer = setTimeout(() => {
      flowInstance.current?.fitView({ padding: 0.2 });
      }, 100);
    };
    refit();
    window.addEventListener("resize", refit);
    // Also refit when the user drags the container's resize handle.
    const observer =
      typeof ResizeObserver !== "undefined" && containerRef.current
        ? new ResizeObserver(refit)
        : null;
    observer?.observe(containerRef.current);
    return () => {
      observer?.disconnect();
      clearTimeout(timer);
      window.removeEventListener("resize", refit);
    };
  }, [baseNodes]);

  const relatedUcas = useMemo(() => {
  if (!selectedNode) {
    return [];
  }

  const allUcas = [
    ...(report?.unsafe_control_actions || []),
    ...(report?.unsupported_uca_candidates || []),
    ...(report?.failed_uca_candidates || []),
    ...(report?.unattempted_uca_candidates || []),
    ...(report?.rejected_uca_candidates || []),
  ];

  const controlActions =
    report?.control_structure
      ?.control_actions || [];

  const nodeId = String(
    selectedNode.id
  );

  const nodeType =
    selectedNode.data?.nodeType;

  // A control-action node maps directly
  // through UnsafeControlAction.control_action_id.
  if (nodeType === "control_action") {
    return allUcas.filter(
      (uca) =>
        String(uca.control_action_id) ===
        nodeId
    );
  }

  // A controller maps first to its outgoing
  // control actions, then from those actions
  // to their associated UCAs.
  if (nodeType === "controller") {
    const relatedActionIds =
      controlActions
        .filter((action) => {
          const sourceController =
            action.source_controller ||
            action.source_controller_id ||
            action.controller_id ||
            action.source;

          return (
            String(sourceController) ===
            nodeId
          );
        })
        .map(
          (action) =>
            String(action.id)
        );

    return allUcas.filter(
      (uca) =>
        relatedActionIds.includes(
          String(uca.control_action_id)
        )
    );
  }

  // A controlled process maps to the
  // control actions targeting that process.
  if (
    nodeType ===
    "controlled_process"
  ) {
    const relatedActionIds =
      controlActions
        .filter((action) => {
          const targetProcess =
            action.target_process ||
            action.target_process_id ||
            action.target;

          return (
            String(targetProcess) ===
            nodeId
          );
        })
        .map(
          (action) =>
            String(action.id)
        );

    return allUcas.filter(
      (uca) =>
        relatedActionIds.includes(
          String(uca.control_action_id)
        )
    );
  }

    return [];
  }, [
    selectedNode,
    report,
  ]);

  // --- HIGHLIGHTING ENGINE MAPPED STRICTLY TO CLICK ---
  const activeNodeId = selectedNode?.id;

  const { highlightedNodes, highlightedEdges } = useMemo(() => {
    const nodeSet = new Set();
    const edgeSet = new Set();

    if (!activeNodeId) return { highlightedNodes: nodeSet, highlightedEdges: edgeSet };

    nodeSet.add(activeNodeId);

    baseEdges.forEach((edge) => {
      const source = edge.logicalSource || edge.source;
      const target = edge.logicalTarget || edge.target;
      if (source === activeNodeId) {
        edgeSet.add(edge.id);
        nodeSet.add(target);
        if (edge.logicalSource) nodeSet.add(edge.source === source ? edge.target : edge.source);
      }
      if (target === activeNodeId) {
        edgeSet.add(edge.id);
        nodeSet.add(source);
        if (edge.logicalSource) nodeSet.add(edge.source === source ? edge.target : edge.source);
      }
    });

    return { highlightedNodes: nodeSet, highlightedEdges: edgeSet };
  }, [activeNodeId, baseEdges]);

  const finalNodes = useMemo(() => {
    const isAnyEffectActive = !!activeNodeId;
    return baseNodes.map((node) => {
      const isSubsystemNode = node.data?.nodeType === "subsystem";
      const isPartofPath = highlightedNodes.has(node.id);
      return {
        ...node,
        style: {
          ...node.style,
          opacity: isSubsystemNode || !isAnyEffectActive || isPartofPath ? 1 : 0.2,
          border: !isSubsystemNode && isPartofPath ? "2px solid #2563EB" : node.style?.border,
          boxShadow: !isSubsystemNode && isPartofPath ? "0 0 16px rgba(37, 99, 233, 0.5)" : "none",
          transition: "opacity 0.2s ease, border-color 0.2s ease, box-shadow 0.2s ease",
        },
      };
    });
  }, [baseNodes, highlightedNodes, activeNodeId]);

  const finalEdges = useMemo(() => {
    const isAnyEffectActive = !!activeNodeId;
    return baseEdges.map((edge) => {
      const isPartofPath = highlightedEdges.has(edge.id);
      return {
        ...edge,
        animated: edge.animated || isPartofPath,
        style: {
          ...edge.style,
          opacity: !isAnyEffectActive || isPartofPath ? 1 : 0.1,
          stroke: isPartofPath ? "#2563EB" : edge.style?.stroke,
          strokeWidth: isPartofPath ? 3.5 : edge.style?.strokeWidth || 1.5,
          transition: "opacity 0.2s ease, stroke 0.2s ease, stroke-width 0.2s ease",
        },
      };
    });
  }, [baseEdges, highlightedEdges, activeNodeId]);

  return (
    <div> 
      <div
        ref={containerRef}
        className="graph-canvas overflow-hidden"
        style={{ height: 650, minHeight: 300, resize: "vertical" }}
      >
        <ReactFlow
          nodes={finalNodes}       
          edges={finalEdges}       
          nodeTypes={nodeTypes}    
          fitView
          fitViewOptions={{ padding: 0.25 }}
          minZoom={0.2}
          onInit={(instance) => {
            flowInstance.current = instance;
          }}
          onNodeClick={(event, node) => setSelectedNode(node)}
          onPaneClick={() => setSelectedNode(null)}
        >
          <MiniMap />
          <Controls />
          <Background color="#BFC3AF" gap={18} size={1}/>
        </ReactFlow>
      </div>
        
      {selectedNode && (
        <div className="rounded-3xl border border-slate-200 bg-white p-6 shadow-md mt-4 transition-all duration-300">
          <div className="flex items-center justify-between border-b border-slate-100 pb-4">
            <div>
              <h3 className="text-xl font-bold text-slate-800">
                {selectedNode.data.label}
              </h3>
              
              <p className="text-sm font-medium text-slate-400 mt-0.5">
                {selectedNode.data?.nodeType === "controller"
                ? "Controller"
                : selectedNode.data?.nodeType === "control_action"
                ? "Control Action"
                : selectedNode.data?.nodeType === "controlled_process"
                ? "Controlled Process"
                : "Control Structure Component"}
              </p>
            </div>
            <button
              onClick={() => setSelectedNode(null)}
              className="rounded-xl px-4 py-2 text-sm font-semibold text-slate-500 hover:bg-slate-100 hover:text-slate-700 transition"
            >
              Dismiss
            </button>
          </div>

          {selectedNode.data?.nodeType === "control_action" && (
            <ControlActionUcaPanel
              controlAction={selectedNode.data.item}
              ucas={relatedUcas}
              isGenerating={generatingActionId === selectedNode.id}
              error={generationError}
              onGenerate={(regenerate) => onGenerateUcas?.(selectedNode.id, regenerate)}
            />
          )}
          <div className="mt-5 grid grid-cols-1 md:grid-cols-2 gap-6">
            <div>
              <div className="text-xs font-bold text-slate-400 uppercase tracking-wider">Node Context ID</div>
              <div className="mt-1.5 font-mono text-xs text-slate-600 bg-slate-50 p-2.5 rounded-xl border border-slate-200/60 break-all">{selectedNode.id}</div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

