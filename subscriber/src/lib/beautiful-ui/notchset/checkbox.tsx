"use client";

import { cn } from "@/lib/utils";

/*
 * Notchset Checkbox parts, shared by both builds: the 16px box (edge at rest, ink on
 * hover, ink fill when checked) whose check draws in (260ms after 60ms), the mixed state's 6px dash
 * that scales in, and the press dip to .86. Plus the tree row used by CheckboxTree.
 */

export const checkboxClass = cn(
  `notchset-focus`,
  "group/cb [--notchset-focus-inset:-4px] peer relative inline-flex size-4 flex-none cursor-pointer items-center justify-center border border-solid border-[var(--notchset-control-edge,var(--input))] bg-background p-0 outline-none",
  "transition-[background-color,border-color,scale] duration-[120ms,120ms,160ms] ease-[linear,linear,var(--notchset-ease-bloom)] hover:border-foreground active:scale-[.86]",
  "data-[checked]:border-foreground data-[checked]:bg-foreground data-[indeterminate]:border-foreground data-[indeterminate]:bg-foreground",
  "data-[state=checked]:border-foreground data-[state=checked]:bg-foreground data-[state=indeterminate]:border-foreground data-[state=indeterminate]:bg-foreground",
  "data-[disabled]:cursor-not-allowed data-[disabled]:opacity-50 aria-invalid:border-[var(--notchset-signal-text,var(--destructive))]",
);

const CHECKED = "group-data-[checked]/cb:[stroke-dashoffset:0] group-data-[state=checked]/cb:[stroke-dashoffset:0] group-data-[checked]/cb:delay-[60ms] group-data-[state=checked]/cb:delay-[60ms] group-data-[checked]/cb:duration-[260ms] group-data-[state=checked]/cb:duration-[260ms]";
const MIXED = "group-data-[indeterminate]/cb:scale-x-100 group-data-[state=indeterminate]/cb:scale-x-100";

/** The check and the dash, drawn in the box's on-ink colour. Rendered always, so both can animate. */
export function CheckboxMarks() {
  return (
    <svg aria-hidden width="10" height="10" viewBox="0 0 10 10" className="pointer-events-none overflow-visible text-background">
      <path
        d="M1.6 5.2 L4 7.5 L8.6 2.4"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.5"
        strokeLinecap="square"
        strokeDasharray="12"
        className={cn("[stroke-dashoffset:12] transition-[stroke-dashoffset] duration-[120ms] ease-[var(--notchset-ease-travel)] group-data-[indeterminate]/cb:[stroke-dashoffset:12] group-data-[state=indeterminate]/cb:[stroke-dashoffset:12]", CHECKED)}
      />
      <line x1="2" y1="5" x2="8" y2="5" stroke="currentColor" strokeWidth="1.5" className={cn("origin-center scale-x-0 [transform-box:fill-box] transition-transform duration-[240ms] ease-[cubic-bezier(.34,1.6,.5,1)]", MIXED)} />
    </svg>
  );
}

/** A 48px tree row: the checkbox, a label and a muted reading; children hang on a rail. */
export const checkboxRowClass = cn(
  "relative flex min-h-12 cursor-pointer items-center gap-3 py-1.5 border-t border-solid border-[var(--notchset-rule,var(--border))] ps-1 text-foreground transition-[background-color] duration-(--notchset-fade) ease-(--notchset-ease-fade) first:border-t-transparent hover:bg-[var(--notchset-faceplate,var(--card))]",
);

export function TreeRail({ last }: { last?: boolean }) {
  return (
    <>
      <span aria-hidden className={cn("absolute start-[11.5px] -top-px w-px bg-[var(--notchset-control-edge,var(--input))]", last ? "h-[25px]" : "h-[49px]")} />
      <span aria-hidden className="absolute start-3 top-[23.5px] h-px w-3.5 bg-[var(--notchset-control-edge,var(--input))]" />
    </>
  );
}
