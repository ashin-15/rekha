"use client";

import { Tooltip } from "@base-ui/react/tooltip";
import { useId, type ReactElement, type ReactNode } from "react";

export function Hint({ children, content }: { children: ReactElement; content: ReactNode }) {
  const id = useId();
  return (
    <Tooltip.Provider delay={300}>
      <Tooltip.Root>
        <Tooltip.Trigger render={children} aria-describedby={id} />
        <Tooltip.Portal>
          <Tooltip.Positioner sideOffset={6} className="hub-hint-positioner">
            <Tooltip.Popup id={id} className="hub-hint" role="tooltip">{content}</Tooltip.Popup>
          </Tooltip.Positioner>
        </Tooltip.Portal>
      </Tooltip.Root>
    </Tooltip.Provider>
  );
}
