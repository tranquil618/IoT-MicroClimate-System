"use client";

/**
 * Dialog (Notchset) v1.0.0 · Beautiful UI
 * Docs: https://beautiful-ui.dev/components/dialog
 * MIT licensed: free to use, change and share.
 */

import * as React from "react";
import { Dialog as DialogPrimitive } from "@base-ui/react/dialog";
import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/notchset/button";
import { NOTCHSET_ROOT, OWN_SOUND, playCue, useNotchsetPortal, withClass, useComposedRefs } from "@/lib/beautiful-ui/notchset/instrument";
import {
  CloseGlyph,
  DialogCloseContext,
  useConfirmClose,
  useDialogSession,
  DialogCompare,
  DialogKicker,
  dialogCloseClass,
  dialogContentClass,
  dialogDescriptionClass,
  dialogFooterClass,
  dialogHeaderClass,
  dialogOverlayClass,
  dialogTitleClass,
} from "@/lib/beautiful-ui/notchset/dialog";

/*
 * Notchset Dialog (Base UI build). shadcn's Dialog, same parts, in Notchset: a scrim that fades,
 * a panel that unrolls from the top and rolls back up, a 32px close key, and a ruled header.
 * Notchset adds DialogKicker, DialogCompare (a before/after table) and DialogConfirm, a key that
 * runs your action (scanner, then a traced check) and closes the dialog when it is done. Focus
 * lands on DialogConfirm (or anything marked data-autofocus), is trapped, and returns to the trigger.
 */

function Dialog({ open, onOpenChange, actionsRef, ...props }: DialogPrimitive.Root.Props) {
  const own = React.useRef<DialogPrimitive.Root.Actions | null>(null);
  const actions = (actionsRef ?? own) as React.RefObject<DialogPrimitive.Root.Actions | null>;
  const sessionRef = useDialogSession(open);
  // DialogConfirm closes through the primitive's own close(), so onOpenChange reports it as usual.
  const ctx = React.useMemo(() => ({ close: () => actions.current?.close(), session: sessionRef }), [actions, sessionRef]);
  return (
    <DialogCloseContext value={ctx}>
      <DialogPrimitive.Root
        data-slot="dialog"
        open={open}
        actionsRef={actions}
        onOpenChange={(next, details) => {
          onOpenChange?.(next, details);
          if (details.isCanceled) return;
          sessionRef.current += 1;
          if (next) playCue(document.activeElement, "tick");
        }}
        {...props}
      />
    </DialogCloseContext>
  );
}

function DialogTrigger(props: DialogPrimitive.Trigger.Props) {
  return <DialogPrimitive.Trigger {...OWN_SOUND} data-slot="dialog-trigger" {...props} />;
}

function DialogPortal({ container, ...props }: DialogPrimitive.Portal.Props) {
  const scoped = useNotchsetPortal();
  return <DialogPrimitive.Portal data-slot="dialog-portal" container={container ?? scoped} {...props} />;
}

function DialogClose(props: DialogPrimitive.Close.Props) {
  return <DialogPrimitive.Close {...OWN_SOUND} data-slot="dialog-close" {...props} />;
}

function DialogOverlay({ className, ...props }: DialogPrimitive.Backdrop.Props) {
  return <DialogPrimitive.Backdrop {...NOTCHSET_ROOT} data-slot="dialog-overlay" className={withClass(dialogOverlayClass, className)} {...props} />;
}

function DialogContent({
  className,
  children,
  showCloseButton = true,
  closeLabel = "Close",
  container,
  ref,
  ...props
}: DialogPrimitive.Popup.Props & { showCloseButton?: boolean; closeLabel?: string; container?: DialogPrimitive.Portal.Props["container"] }) {
  const popup = React.useRef<HTMLDivElement>(null);
  // Your ref and the popup's own (autofocus lookup) both get the element.
  const refs = useComposedRefs<HTMLDivElement>(ref, popup);
  return (
    <DialogPortal container={container}>
      <DialogOverlay />
      <DialogPrimitive.Popup
        {...NOTCHSET_ROOT}
        ref={refs}
        data-slot="dialog-content"
        initialFocus={() => popup.current?.querySelector<HTMLElement>("[data-autofocus]") ?? true}
        className={withClass(dialogContentClass, className)}
        {...props}
      >
        {children}
        {showCloseButton && (
          <DialogPrimitive.Close {...OWN_SOUND} data-slot="dialog-close" aria-label={closeLabel} className={dialogCloseClass}>
            <CloseGlyph />
          </DialogPrimitive.Close>
        )}
      </DialogPrimitive.Popup>
    </DialogPortal>
  );
}

function DialogHeader({ className, ...props }: React.ComponentProps<"div">) {
  return <div data-slot="dialog-header" className={cn(dialogHeaderClass, className)} {...props} />;
}

/** As shadcn's: `showCloseButton` adds an outline Close key after the footer's own actions. */
function DialogFooter({ className, showCloseButton = false, children, ...props }: React.ComponentProps<"div"> & { showCloseButton?: boolean }) {
  return (
    <div data-slot="dialog-footer" className={cn(dialogFooterClass, className)} {...props}>
      {children}
      {showCloseButton && (
        <DialogPrimitive.Close render={<Button variant="outline" />}>Close</DialogPrimitive.Close>
      )}
    </div>
  );
}

function DialogTitle({ className, ...props }: DialogPrimitive.Title.Props) {
  return <DialogPrimitive.Title data-slot="dialog-title" className={withClass(dialogTitleClass, className)} {...props} />;
}

function DialogDescription({ className, ...props }: DialogPrimitive.Description.Props) {
  return <DialogPrimitive.Description data-slot="dialog-description" className={withClass(dialogDescriptionClass, className)} {...props} />;
}

/**
 * The confirm key: runs `onConfirm` (return a Promise) with the scanner and `loadingLabel`, traces
 * its check with `successLabel`, then closes the dialog after `closeDelay` (1000ms). Focus lands here.
 */
function DialogConfirm({
  onConfirm,
  loadingLabel = "Working",
  successLabel = "Done",
  closeDelay = 1000,
  children,
  ...props
}: Omit<React.ComponentProps<typeof Button>, "onClick"> & { onConfirm?: () => unknown; closeDelay?: number }) {
  const closeAfter = useConfirmClose(closeDelay);
  return (
    <Button
      data-autofocus=""
      size="lg"
      loadingLabel={loadingLabel}
      successLabel={successLabel}
      className="min-w-[132px]"
      onClick={() => {
        const done = Promise.resolve(onConfirm?.());
        closeAfter(done);
        return done;
      }}
      {...props}
    >
      {children}
    </Button>
  );
}

export { Dialog, DialogClose, DialogCompare, DialogConfirm, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogKicker, DialogOverlay, DialogPortal, DialogTitle, DialogTrigger };
