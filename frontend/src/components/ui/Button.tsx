// Adapted from the shadcn/ui Button pattern. MIT, see docs/EXTERNAL_RESOURCES.md.
import type { ComponentProps } from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { twMerge } from "tailwind-merge";

const variants = cva(
  "inline-flex items-center justify-center gap-2 rounded-lg px-4 h-10 font-semibold transition-colors disabled:opacity-45 disabled:cursor-not-allowed",
  {
    variants: {
      variant: {
        primary: "bg-blue-600 hover:bg-blue-500 text-white",
        secondary:
          "bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700",
        danger:
          "bg-rose-950 hover:bg-rose-900 border border-rose-800 text-rose-200",
      },
    },
    defaultVariants: { variant: "primary" },
  },
);
export function Button({
  variant,
  className,
  ...props
}: ComponentProps<"button"> & VariantProps<typeof variants>) {
  return (
    <button className={twMerge(variants({ variant }), className)} {...props} />
  );
}
