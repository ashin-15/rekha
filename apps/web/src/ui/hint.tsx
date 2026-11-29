"use client";

import { Tooltip } from "@base-ui/react/tooltip";
import { useId, type ReactElement, type ReactNode } from "react";

export function Hint({ children, content, describe = true }: { children: ReactElement; content: ReactNode; describe?: boolean }) {
  const id = useId();
  return (
    <Tooltip.Provider delay={300}>
      <Tooltip.Root>
        <Tooltip.Trigger render={children} aria-describedby={describe ? id : undefined} />
        <Tooltip.Portal>
          <Tooltip.Positioner sideOffset={6} className="hub-hint-positioner">
            <Tooltip.Popup id={id} className="hub-hint" role="tooltip">{content}</Tooltip.Popup>
          </Tooltip.Positioner>
        </Tooltip.Portal>
      </Tooltip.Root>
    </Tooltip.Provider>
  );
}
