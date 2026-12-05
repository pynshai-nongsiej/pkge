import { memo } from "react";
import { Handle, Position, type NodeProps } from "@xyflow/react";
import clsx from "clsx";
import { entityMeta } from "@/lib/entityMeta";

export interface EntityNodeData extends Record<string, unknown> {
  label: string;
  type: string;
  mentionCount: number;
  confidence: number;
  dimmed?: boolean;
  highlighted?: boolean;
  radius: number;
}

function EntityNodeComponent({ data, selected }: NodeProps) {
  const nodeData = data as EntityNodeData;
  const meta = entityMeta(nodeData.type);
  const radius = nodeData.radius;
  return (
    <div
      className={clsx(
        "group relative flex flex-col items-center transition-opacity duration-200",
        nodeData.dimmed && "opacity-20",
      )}
      style={{ width: radius * 2 }}
    >
      <Handle type="target" position={Position.Top} className="!h-1 !w-1 !border-0 !bg-transparent" />
      <div
        className={clsx(
          "relative flex items-center justify-center rounded-full border text-center font-semibold text-white shadow-lg transition-transform duration-150 group-hover:scale-105",
          selected && "ring-2 ring-white/70",
          nodeData.highlighted && "ring-2 ring-amber",
        )}
        style={{
          width: radius * 2,
          height: radius * 2,
          background: `radial-gradient(circle at 30% 25%, ${meta.color}dd, ${meta.color}55 60%, #0b0d13 100%)`,
          borderColor: `${meta.color}aa`,
          boxShadow: selected ? `0 0 0 2px ${meta.color}, 0 10px 30px -8px ${meta.color}` : `0 8px 24px -12px ${meta.color}`,
        }}
      >
        <span className="px-1 text-[10px] font-bold leading-tight drop-shadow" style={{ fontSize: Math.max(9, Math.min(12, radius / 2.2)) }}>
          {nodeData.label.length > 18 ? `${nodeData.label.slice(0, 16)}…` : nodeData.label}
        </span>
      </div>
      <div className="pointer-events-none mt-1 max-w-[160px] text-center">
        <p className="truncate text-[10px] font-medium text-ink-200">{nodeData.label}</p>
        <p className="text-[9px] uppercase tracking-wide" style={{ color: meta.color }}>
          {meta.label}
        </p>
      </div>
      <Handle type="source" position={Position.Bottom} className="!h-1 !w-1 !border-0 !bg-transparent" />
    </div>
  );
}

export const EntityNode = memo(EntityNodeComponent);
