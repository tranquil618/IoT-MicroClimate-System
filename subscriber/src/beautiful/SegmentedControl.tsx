/** Beautiful UI SegmentedControl：按真实按钮宽度测量的 GPU 合成平滑滑块（与基座同源）。 */
import { useCallback, useEffect, useLayoutEffect, useRef, useState } from 'react';

export interface SegmentOption<T extends string> {
  value: T;
  label: string;
  count?: number;
}

export function SegmentedControl<T extends string>({
  label,
  options,
  value,
  onChange,
  size = 'md',
  roleMode = 'group',
}: {
  label: string;
  options: readonly SegmentOption<T>[];
  value: T;
  onChange: (next: T) => void;
  size?: 'sm' | 'md';
  roleMode?: 'group' | 'tabs';
}) {
  const trackRef = useRef<HTMLDivElement>(null);
  const btnRefs = useRef<Map<T, HTMLButtonElement>>(new Map());
  const [thumb, setThumb] = useState<{ left: number; width: number; animated: boolean } | null>(null);

  const measure = useCallback(
    (animate: boolean) => {
      const btn = btnRefs.current.get(value);
      if (!btn) return;
      const left = btn.offsetLeft;
      const width = btn.offsetWidth;
      setThumb((prev) => {
        if (prev && prev.left === left && prev.width === width) return prev;
        return { left, width, animated: animate && prev !== null };
      });
    },
    [value],
  );

  const optionsKey = options.map((o) => `${o.value}:${o.label}:${o.count ?? ''}`).join('|');

  useLayoutEffect(() => {
    measure(true);
  }, [measure, optionsKey]);

  useEffect(() => {
    const el = trackRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return;
    const ro = new ResizeObserver(() => measure(false));
    ro.observe(el);
    return () => ro.disconnect();
  }, [measure]);

  const isTabs = roleMode === 'tabs';
  return (
    <div
      ref={trackRef}
      role={isTabs ? 'tablist' : 'group'}
      aria-label={label}
      className={size === 'sm' ? 'bui-segments bui-segments-sm' : 'bui-segments'}
    >
      <span
        aria-hidden="true"
        className={`bui-segments-thumb${thumb?.animated ? ' is-animated' : ''}`}
        style={
          thumb
            ? {
                width: `${thumb.width}px`,
                transform: `translate3d(${thumb.left}px, 0, 0)`,
                opacity: 1,
              }
            : { opacity: 0 }
        }
      />
      {options.map((opt) => (
        <button
          key={opt.value}
          ref={(node) => {
            if (node) btnRefs.current.set(opt.value, node);
            else btnRefs.current.delete(opt.value);
          }}
          type="button"
          role={isTabs ? 'tab' : undefined}
          aria-selected={isTabs ? opt.value === value : undefined}
          aria-pressed={!isTabs ? opt.value === value : undefined}
          onClick={() => onChange(opt.value)}
        >
          {opt.label}
          {opt.count !== undefined && (
            <span style={{ marginLeft: 5, opacity: 0.55, fontVariantNumeric: 'tabular-nums' }}>
              {opt.count}
            </span>
          )}
        </button>
      ))}
    </div>
  );
}
