import type * as React from "react";
import { Input as InputPrimitive } from "@base-ui/react/input";
import { cn } from "@/lib/utils";
import { InputField } from "@/lib/beautiful-ui/notchset/field";
import { inputClass } from "@/lib/beautiful-ui/notchset/field-classes";
import { NOTCHSET_ROOT } from "@/lib/beautiful-ui/notchset/root";

/*
 * Notchset Input (Base UI build). shadcn's Input in Notchset: a 40px mono field whose focus is a 2px
 * ink trace drawn along its bottom edge, with a signal caret and a signal-tint selection; invalid
 * turns the edge and the trace signal. InputField is the full instrument: label, counter, node,
 * prefix, clear key and a live helper that validates as you type.
 */

function Input({ className, type, ...props }: InputPrimitive.Props) {
  return (
    <InputPrimitive
      {...NOTCHSET_ROOT}
      type={type}
      data-slot="input"
      // A string unless you pass a function: functions can't cross into this client primitive from a Server Component.
      className={typeof className === "function" ? (state) => cn(inputClass, className(state)) : cn(inputClass, className)}
      {...props}
    />
  );
}

export { Input, InputField };
export type { InputFieldProps } from "@/lib/beautiful-ui/notchset/field";
export type InputProps = React.ComponentProps<typeof Input>;
