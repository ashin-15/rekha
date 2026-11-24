import type { ComponentProps } from "react";
import styles from "./login.module.css";

// The shadcn/ui Field composition using Rekha's existing CSS Modules.
export function FieldGroup(props: ComponentProps<"fieldset">) {
  return <fieldset {...props} className={styles.fieldGroup} />;
}

export function Field(props: ComponentProps<"div">) {
  return <div {...props} className={styles.field} />;
}

export function FieldLabel(props: ComponentProps<"label">) {
  return <label {...props} className={styles.fieldLabel} />;
}

export function FieldDescription(props: ComponentProps<"p">) {
  return <p {...props} className={styles.fieldDescription} />;
}

export function Input(props: ComponentProps<"input">) {
  return <input {...props} className={styles.input} />;
}

export function InputGroup({ children }: Pick<ComponentProps<"div">, "children">) {
  return <div className={styles.inputGroup}>{children}</div>;
}

export function InputGroupInput(props: ComponentProps<"input">) {
  return <Input {...props} />;
}

export function InputGroupAddon({ children }: Pick<ComponentProps<"div">, "children">) {
  return <div className={styles.inputAddon}>{children}</div>;
}
