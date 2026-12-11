export function SkeletonRows({ count = 4 }: { count?: number }) {
  return (
    <div className="space-y-2.5 py-2">
      {Array.from({ length: count }).map((_, idx) => (
        <div
          key={idx}
          className="h-12 w-full animate-pulse rounded-md border border-[var(--border-subtle)] bg-[var(--bg-surface)]"
        />
      ))}
    </div>
  );
}
