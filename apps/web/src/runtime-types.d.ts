// Better Auth references its optional Bun database adapter in its public types.
/// <reference types="bun-types/sqlite" />

import type { URLPattern as Pattern } from "urlpattern-polyfill";

// Next.js references URLPattern in its declarations even when the app targets TS 5.
declare global {
  type URLPatternInput = NonNullable<ConstructorParameters<typeof Pattern>[0]>;
  interface URLPatternOptions {
    ignoreCase?: boolean;
  }
}
