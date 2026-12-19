import { migrateAndSeed } from "./lib/migrate";
import { startDispatcher } from "./lib/dispatcher";

declare global {
  // eslint-disable-next-line no-var
  var vocStartup: Promise<void> | undefined;
}

export async function registerNodeInstrumentation(): Promise<void> {
  if (!globalThis.vocStartup) {
    globalThis.vocStartup = (async () => {
      await migrateAndSeed();
      startDispatcher();
    })();
  }
  await globalThis.vocStartup;
}
