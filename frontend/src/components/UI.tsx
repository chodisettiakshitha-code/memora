import React from "react";

export const RetentionBadge: React.FC<{
  retention?: number | null;
  dataStatus?: string;
  uncertainty?: number | null;
}> = ({ retention, dataStatus, uncertainty }) => {
  if (retention === null || retention === undefined || dataStatus === "collecting_learning_data") {
    if (retention === null || retention === undefined) {
      return (
        <span className="inline-flex items-center gap-1.5 rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
          <span className="h-1.5 w-1.5 rounded-full bg-slate-400" />
          Collecting learning data
        </span>
      );
    }
  }

  let cls = "bg-[#16A37A]/10 text-[#16A37A] dark:bg-[#16A37A]/20";
  if (retention < 55) {
    cls = "bg-[#E35D6A]/12 text-[#E35D6A] dark:bg-[#E35D6A]/20";
  } else if (retention < 75) {
    cls = "bg-[#E8A23A]/15 text-[#b77715] dark:bg-[#E8A23A]/20 dark:text-[#E8A23A]";
  }

  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-semibold ${cls}`}
      title={uncertainty ? `Estimated retention ±${uncertainty}%` : "Estimated retention"}
    >
      ~{Math.round(retention)}% est.
      {uncertainty ? <span className="font-normal opacity-75">±{Math.round(uncertainty)}%</span> : null}
    </span>
  );
};

export const PriorityBadge: React.FC<{ priority: string }> = ({ priority }) => {
  const map: Record<string, string> = {
    critical: "bg-[#E35D6A]/15 text-[#E35D6A]",
    high: "bg-[#E8A23A]/15 text-[#b77715] dark:text-[#E8A23A]",
    medium: "bg-[#6558E8]/12 text-[#6558E8] dark:text-[#8B9CF6]",
    low: "bg-[#16A37A]/12 text-[#16A37A]",
  };
  return (
    <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${map[priority] || map.medium}`}>
      {priority}
    </span>
  );
};

export const EmptyState: React.FC<{
  icon: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}> = ({ icon, title, description, action }) => (
  <div className="memora-card flex flex-col items-center justify-center px-6 py-12 text-center">
    <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#6558E8]/10 text-[#6558E8]">
      {icon}
    </div>
    <h3 className="text-base font-semibold text-slate-900 dark:text-slate-100">{title}</h3>
    <p className="mt-1.5 max-w-md text-sm text-slate-500 dark:text-slate-400">{description}</p>
    {action ? <div className="mt-5">{action}</div> : null}
  </div>
);

export const PageHeader: React.FC<{
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}> = ({ title, subtitle, actions }) => (
  <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
    <div>
      <h1 className="text-2xl font-semibold tracking-tight text-slate-900 dark:text-white">{title}</h1>
      {subtitle ? <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{subtitle}</p> : null}
    </div>
    {actions ? <div className="flex flex-wrap items-center gap-2.5">{actions}</div> : null}
  </div>
);

export const RetentionGauge: React.FC<{
  value?: number | null;
  size?: number;
  label?: string;
}> = ({ value, size = 56, label }) => {
  const pct = value !== null && value !== undefined ? Math.max(0, Math.min(100, value)) : 0;
  const strokeWidth = 5;
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (pct / 100) * circumference;

  const color =
    value === null || value === undefined
      ? "#94A3B8"
      : pct < 55
      ? "#E35D6A"
      : pct < 75
      ? "#E8A23A"
      : "#16A37A";

  return (
    <div className="relative inline-flex shrink-0 items-center justify-center" style={{ width: size, height: size }}>
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="currentColor"
          strokeWidth={strokeWidth}
          className="text-slate-100 dark:text-slate-800"
        />
        {value !== null && value !== undefined ? (
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke={color}
            strokeWidth={strokeWidth}
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
            strokeLinecap="round"
            className="transition-all duration-500"
          />
        ) : null}
      </svg>
      <span className="tabular-nums absolute text-[11px] font-bold text-slate-800 dark:text-slate-100">
        {value !== null && value !== undefined ? `${Math.round(pct)}%` : label || "—"}
      </span>
    </div>
  );
};

export const ConfidenceMeter: React.FC<{
  confidence?: number | null;
  uncertainty?: number | null;
}> = ({ confidence, uncertainty }) => {
  const confPct = confidence ? Math.round(confidence * 100) : 25;
  return (
    <div className="space-y-1.5">
      <div className="flex items-center justify-between text-[11px]">
        <span className="text-slate-500">Model Confidence</span>
        <span className="tabular-nums font-semibold text-slate-700 dark:text-slate-200">
          {confPct}% {uncertainty ? `(±${uncertainty}%)` : ""}
        </span>
      </div>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
        <div
          className="h-full rounded-full bg-[#6558E8] transition-all duration-500"
          style={{ width: `${Math.min(100, Math.max(8, confPct))}%` }}
        />
      </div>
    </div>
  );
};
