import "./skeleton.css";

export function Skeleton({ className = "" }: Readonly<{ className?: string }>) {
  return <span className={`skeleton ${className}`} aria-hidden="true" />;
}

export function SkeletonState({
  label = "Cargando información…",
  variant = "rows",
}: Readonly<{
  label?: string;
  variant?: "chatbots" | "metrics" | "rows" | "form";
}>) {
  return (
    <div className={`skeleton-state skeleton-state-${variant}`}>
      <p className="skeleton-label" role="status">
        {label}
      </p>
      <div aria-hidden="true">
        {variant === "metrics" ? (
          <>
            <div className="metric-grid">
              {[0, 1, 2, 3].map((item) => (
                <div className="metric-card skeleton-stack" key={item}>
                  <Skeleton className="skeleton-title" />
                  <Skeleton className="skeleton-value" />
                  <Skeleton />
                </div>
              ))}
            </div>
            <Skeleton className="skeleton-chart" />
          </>
        ) : (
          <div className={`skeleton-${variant}`}>
            {[0, 1, 2].map((item) => (
              <div className="skeleton-item skeleton-stack" key={item}>
                <Skeleton className="skeleton-title" />
                <Skeleton />
                <Skeleton className="skeleton-short" />
                {variant === "chatbots" ? (
                  <Skeleton className="skeleton-control" />
                ) : null}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
