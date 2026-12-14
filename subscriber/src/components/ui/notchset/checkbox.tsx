"use client";

/**
 * Checkbox (Notchset) v1.0.0 · Beautiful UI
 * Docs: https://beautiful-ui.dev/components/checkbox
 * MIT licensed: free to use, change and share.
 */

import * as React from "react";
import { Checkbox as CheckboxPrimitive } from "@base-ui/react/checkbox";
import { cn } from "@/lib/utils";
import { NOTCHSET_ROOT, OWN_SOUND, playCue, withClass } from "@/lib/beautiful-ui/notchset/instrument";
import { CheckboxMarks, TreeRail, checkboxClass, checkboxRowClass } from "@/lib/beautiful-ui/notchset/checkbox";

/*
 * Notchset Checkbox (Base UI build). shadcn's Checkbox, same API, in Notchset: a 16px square whose
 * check draws in, a mixed dash, and a press dip. CheckboxTree is the designed group: a tri-state
 * parent row that toggles every child, its own collapse key, and children that unfold on a rail.
 */

function Checkbox({ className, onCheckedChange, ...props }: CheckboxPrimitive.Root.Props) {
  return (
    <CheckboxPrimitive.Root
      {...NOTCHSET_ROOT}
      data-slot="checkbox"
      onCheckedChange={(c, d) => {
        onCheckedChange?.(c, d);
        playCue(document.activeElement, "tick");
      }}
      className={withClass(checkboxClass, className)}
      {...props}
    >
      <CheckboxMarks />
    </CheckboxPrimitive.Root>
  );
}

export type CheckboxTreeItem = { id: string; label: React.ReactNode; meta?: React.ReactNode };

/** A parent that checks all, a collapse key, and child rows on a rail (380ms open, 260ms close). */
function CheckboxTree({
  label,
  meta,
  items,
  value,
  onValueChange,
  defaultOpen = true,
  labels,
  className,
}: {
  label: React.ReactNode;
  meta?: (on: number, of: number) => React.ReactNode;
  items: readonly CheckboxTreeItem[];
  value: readonly string[];
  onValueChange: (value: string[]) => void;
  defaultOpen?: boolean;
  labels?: { show?: string; hide?: string };
  className?: string;
}) {
  const uid = React.useId();
  const [open, setOpen] = React.useState(defaultOpen);
  const on = items.filter((i) => value.includes(i.id)).length;
  const all = on === items.length;
  const some = on > 0 && !all;
  return (
    <div {...NOTCHSET_ROOT} data-slot="checkbox-tree" className={cn("border-t border-b border-solid border-t-foreground border-b-[var(--notchset-rule,var(--border))]", className)}>
      {/* The row toggles its checkbox; the box's own click doesn't bubble, so nothing toggles twice. */}
      <div className={checkboxRowClass} onClick={() => onValueChange(all ? [] : items.map((i) => i.id))}>
        <Checkbox aria-labelledby={`${uid}-label`} checked={all} indeterminate={some} onClick={(e) => e.stopPropagation()} onCheckedChange={() => onValueChange(all ? [] : items.map((i) => i.id))} />
        <span id={`${uid}-label`} className="min-w-0 flex-1 font-sans text-sm font-medium [overflow-wrap:anywhere]">
          {label}
        </span>
        <span className="flex-none font-mono text-[10px] tracking-[0.06em] whitespace-nowrap text-muted-foreground tabular-nums">{meta ? meta(on, items.length) : `${on} OF ${items.length} ON`}</span>
        <button
          {...OWN_SOUND}
          type="button"
          aria-expanded={open}
          aria-controls={`${uid}-kids`}
          aria-labelledby={`${uid}-toggle ${uid}-label`}
          onClick={(e) => {
            e.stopPropagation();
            playCue(e.currentTarget, "tick");
            setOpen((o) => !o);
          }}
          className={cn(`notchset-focus`, "[--notchset-focus-inset:-3px] flex size-8 flex-none cursor-pointer items-center justify-center border-0 border-s border-solid border-[var(--notchset-rule,var(--border))] bg-transparent p-0 text-foreground pointer-coarse:size-11")}
        >
          <span id={`${uid}-toggle`} className="sr-only">
            {open ? (labels?.hide ?? "Hide") : (labels?.show ?? "Show")}
          </span>
          <svg aria-hidden width="10" height="10" viewBox="0 0 12 12" className={cn("transition-transform duration-[320ms] ease-[cubic-bezier(.34,1.5,.5,1)]", open && "rotate-180")}>
            <path d="M2.5 4.5 L6 8 L9.5 4.5" fill="none" stroke="currentColor" strokeWidth="1.4" strokeLinecap="square" />
          </svg>
        </button>
      </div>
      <div
        id={`${uid}-kids`}
        inert={!open || undefined}
        className={cn("grid transition-[grid-template-rows]", open ? "grid-rows-[1fr] duration-[380ms] ease-[var(--notchset-ease-unfold)]" : "grid-rows-[0fr] delay-[60ms] duration-[260ms] ease-[var(--notchset-ease-travel)]")}
      >
        <div className="min-h-0 overflow-hidden">
          {items.map((it, i) => (
            <div
              key={it.id}
              onClick={() => onValueChange(value.includes(it.id) ? value.filter((v) => v !== it.id) : [...value, it.id])}
              className={cn(
                checkboxRowClass,
                "ps-9 pe-1 first:border-t-[var(--notchset-rule,var(--border))] transition-[background-color,opacity,translate]",
                open ? "translate-y-0 opacity-100 duration-[120ms,200ms,380ms] ease-[linear,linear,cubic-bezier(.34,1.3,.5,1)]" : "-translate-y-1.5 opacity-0 duration-100",
              )}
              style={open ? { transitionDelay: `0ms, ${120 + i * 50}ms, ${120 + i * 50}ms` } : undefined}
            >
              <TreeRail last={i === items.length - 1} />
              <Checkbox
                aria-labelledby={`${uid}-item-${i}`}
                checked={value.includes(it.id)}
                onClick={(e) => e.stopPropagation()}
                onCheckedChange={(c) => onValueChange(c ? [...value, it.id] : value.filter((v) => v !== it.id))}
              />
              <span id={`${uid}-item-${i}`} className="min-w-0 flex-1 font-sans text-[13.5px] [overflow-wrap:anywhere]">
                {it.label}
              </span>
              {it.meta && <span className="flex-none font-mono text-[10px] tracking-[0.06em] whitespace-nowrap text-muted-foreground">{it.meta}</span>}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export { Checkbox, CheckboxTree };
