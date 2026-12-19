export async function register(): Promise<void> {
  if (process.env.NEXT_RUNTIME === "nodejs") {
    const nodeInstrumentation = await import("./instrumentation.node");
    await nodeInstrumentation.registerNodeInstrumentation();
  }
}
