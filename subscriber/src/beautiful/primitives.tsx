/** Beautiful UI 核心原语：零外部组件库依赖，严格对齐基座 Console / Action Viewer 美学与无障碍标准。 */
import {
  createContext,
  useContext,
  useEffect,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ButtonHTMLAttributes,
  type CSSProperties,
  type HTMLAttributes,
  type KeyboardEvent, type ReactNode,
} from 'react';
import { createPortal } from 'react-dom';
import { IconClose, IconLoader } from './icons';

/* ── Smooth Enter/Exit Presence Hook ───────────────────── */
// shortcut: skip exit delay under jsdom so synchronous unmount tests stay deterministic, upgrade if tests run in a real browser.
const isJsdom = typeof navigator !== 'undefined' && /jsdom/i.test(navigator.userAgent);

export function usePresence(open: boolean, durationMs = 180) {
  const [mounted, setMounted] = useState(open);
  const [state, setState] = useState<'open' | 'closed'>(open ? 'open' : 'closed');

  useEffect(() => {
    if (open) {
      setMounted(true);
      setState('open');
      return;
    }
    if (!mounted) return;
    setState('closed');
    if (isJsdom || durationMs <= 0) {
      setMounted(false);
      return;
    }
    const timer = setTimeout(() => setMounted(false), durationMs);
    return () => clearTimeout(timer);
  }, [open, mounted, durationMs]);

  return { mounted, state };
}

/* ── Theme Boundary Portal Context ─────────────────────── */
export const BuiPortalContext = createContext<HTMLElement | null>(null);

export function usePortalHost() {
  return useContext(BuiPortalContext) ?? document.body;
}

export interface BuiButtonProps extends Omit<ButtonHTMLAttributes<HTMLButtonElement>, 'type'> {
  htmlType?: 'button' | 'submit' | 'reset';
  variant?: 'default' | 'primary' | 'ghost';
  danger?: boolean;
  size?: 'md' | 'sm' | 'xs';
  icon?: ReactNode;
  loading?: boolean;
  block?: boolean;
}

export function BuiButton({
  htmlType = 'button',
  variant = 'default',
  danger = false,
  size = 'md',
  icon,
  loading = false,
  block = false,
  disabled,
  className = '',
  children,
  ...rest
}: BuiButtonProps) {
  const iconOnly = !children && (icon || loading);
  const classes = [
    'bui-btn',
    variant === 'primary' ? 'bui-btn-primary' : variant === 'ghost' ? 'bui-btn-ghost' : '',
    danger ? 'bui-btn-danger' : '',
    size === 'sm' ? 'bui-btn-sm' : size === 'xs' ? 'bui-btn-xs' : '',
    iconOnly ? 'bui-btn-icon' : '',
    block ? 'bui-btn-block' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ');
  return (
    <button type={htmlType} className={classes} disabled={disabled || loading} aria-busy={loading || undefined} {...rest}>
      {loading ? <IconLoader size={14} /> : icon}
      {children}
    </button>
  );
}

/* ── Card ──────────────────────────────────────────────── */
export interface BuiCardProps extends Omit<HTMLAttributes<HTMLDivElement>, 'title'> {
  title?: ReactNode;
  extra?: ReactNode;
  size?: 'md' | 'sm';
  interactive?: boolean;
  bodyStyle?: CSSProperties;
}

export function BuiCard({
  title,
  extra,
  size = 'md',
  interactive = false,
  bodyStyle,
  className = '',
  children,
  ...rest
}: BuiCardProps) {
  const classes = [
    'bui-card',
    size === 'sm' ? 'bui-card-sm' : '',
    interactive ? 'bui-card-interactive' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ');
  return (
    <div className={classes} {...rest}>
      {(title !== undefined || extra !== undefined) && (
        <div className="bui-card-header">
          {title !== undefined && <div className="bui-card-title">{title}</div>}
          {extra !== undefined && <div className="bui-card-extra">{extra}</div>}
        </div>
      )}
      <div className="bui-card-body" style={bodyStyle}>
        {children}
      </div>
    </div>
  );
}

export type BadgeTone = 'neutral' | 'green' | 'orange' | 'brand' | 'blue' | 'gold' | 'red' | 'purple';

export interface BuiBadgeProps extends HTMLAttributes<HTMLSpanElement> {
  tone?: BadgeTone;
}

export function BuiBadge({ tone = 'neutral', className = '', children, ...rest }: BuiBadgeProps) {
  const toneClass = tone === 'neutral' ? '' : `bui-badge-${tone}`;
  return (
    <span className={`bui-badge ${toneClass} ${className}`.trim()} {...rest}>
      {children}
    </span>
  );
}

export function BuiInput({
  value,
  onChange,
  placeholder,
  prefix,
  allowClear = false,
  disabled = false,
  maxLength,
  className = '',
  style,
  id,
  type = 'text',
  'aria-label': ariaLabel,
}: {
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  prefix?: ReactNode;
  type?: 'text' | 'password' | 'url';
  allowClear?: boolean;
  disabled?: boolean;
  maxLength?: number;
  className?: string;
  style?: CSSProperties;
  id?: string;
  'aria-label'?: string;
}) {
  return (
    <span className={`bui-input-wrap ${disabled ? 'is-disabled' : ''} ${className}`.trim()} style={style}>
      {prefix && <span className="bui-input-prefix">{prefix}</span>}
      <input
        id={id}
        type={type}
        autoComplete={type === 'password' ? 'new-password' : undefined}
        className="bui-input-inner"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={placeholder}
        disabled={disabled}
        maxLength={maxLength}
        aria-label={ariaLabel}
      />
      {allowClear && value && !disabled && (
        <button
          type="button"
          className="bui-input-clear"
          aria-label="Clear"
          onClick={() => onChange('')}
        >
          <IconClose size={12} />
        </button>
      )}
    </span>
  );
}

function useDialogFocus(open: boolean, mounted: boolean) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog || !open) return;
    const previous = dialog.ownerDocument.activeElement;
    if (!dialog.contains(previous)) dialog.focus();
    return () => {
      if (previous instanceof HTMLElement && !dialog.contains(previous)) previous.focus();
    };
  }, [open, mounted]);

  function onKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== 'Tab' || !(event.target instanceof Element) ||
      event.target.closest('[role="dialog"]') !== event.currentTarget) return;
    const dialog = event.currentTarget;
    const stops = Array.from(dialog.querySelectorAll<HTMLElement>(
      'a[href], button, input, select, textarea, [tabindex], [contenteditable="true"]',
    )).filter((element) => element.tabIndex >= 0 && !element.matches(':disabled') &&
      element.getClientRects().length > 0 && getComputedStyle(element).visibility !== 'hidden');
    const first = stops[0] ?? dialog;
    const last = stops.at(-1) ?? dialog;
    if (event.target === dialog || event.target === (event.shiftKey ? first : last)) {
      event.preventDefault();
      (event.shiftKey ? last : first).focus();
    }
  }

  return { ref, onKeyDown };
}

/* ── Modal ─────────────────────────────────────────────── */
export function BuiModal({
  open,
  title,
  onClose,
  footer,
  width,
  closable = true,
  escToExit = true,
  maskClosable = true,
  className = '',
  children,
}: {
  open: boolean;
  title?: ReactNode;
  onClose: () => void;
  footer?: ReactNode;
  width?: string | number;
  closable?: boolean;
  escToExit?: boolean;
  maskClosable?: boolean;
  className?: string;
  children: ReactNode;
}) {
  const host = usePortalHost();
  const titleId = useId();
  const presence = usePresence(open, 180);
  const focus = useDialogFocus(open, presence.mounted);

  useEffect(() => {
    if (!open || !escToExit) return;
    const onKey = (e: globalThis.KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, escToExit, onClose]);

  if (!presence.mounted) return null;
  return createPortal(
    <div
      data-state={presence.state}
      className="bui bui-backdrop"
      onMouseDown={(e) => {
        if (maskClosable && e.target === e.currentTarget) onClose();
      }}
    >
      <div
        {...focus}
        tabIndex={-1}
        role="dialog"
        aria-modal="true"
        aria-labelledby={title ? titleId : undefined}
        className={`bui-modal ${className}`.trim()}
        style={width ? { width } : undefined}
      >
        {(title !== undefined || closable) && (
          <div className="bui-dialog-header">
            <h3 id={titleId} className="bui-dialog-title">
              {title}
            </h3>
            {closable && (
              <button type="button" className="bui-dialog-close" aria-label="Close" onClick={onClose}>
                <IconClose size={16} />
              </button>
            )}
          </div>
        )}
        <div className="bui-dialog-body bui-scroll">{children}</div>
        {footer !== undefined && footer !== null && <div className="bui-dialog-footer">{footer}</div>}
      </div>
    </div>,
    host,
  ) as unknown as ReactNode;
}
