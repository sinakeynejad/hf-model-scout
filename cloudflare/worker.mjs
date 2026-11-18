// This Worker only starts GitHub jobs. Model and Telegram credentials stay on GitHub.
const slots = new Map([["6:17", 1], ["9:43", 2], ["13:23", 3], ["15:47", 4], ["17:29", 5]]);

export async function dispatch(controller, env, request = fetch) {
  const at = new Date(controller.scheduledTime);
  if (!Number.isFinite(at.getTime())) throw new Error("Invalid scheduled timestamp");
  at.setUTCSeconds(0, 0);
  const mode = env.DISPATCH_MODE || "preview";
  if (!["preview", "cloud_publish"].includes(mode)) throw new Error("Invalid DISPATCH_MODE");
  const slot = slots.get(`${at.getUTCHours()}:${at.getUTCMinutes()}`);
  const smokePreview = mode === "preview" && env.PREVIEW_ON_ANY_TICK === "true";
  if (!slot && !smokePreview) return { skipped: true };
  const repository = env.GITHUB_REPOSITORY || "sinakeynejad/hf-model-scout";
  if (!/^[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+$/.test(repository)) throw new Error("Invalid repository");
  if (!env.GITHUB_DISPATCH_TOKEN) throw new Error("Set the GITHUB_DISPATCH_TOKEN Worker secret");
  const inputs = {
    mode, slot: slot ? String(slot) : "", scheduled_at: at.toISOString(),
  };
  const response = await request(
    `https://api.github.com/repos/${repository}/actions/workflows/model-scout.yml/dispatches`,
    {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.GITHUB_DISPATCH_TOKEN}`,
        Accept: "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "hf-scout-cloudflare-scheduler",
        "X-GitHub-Api-Version": "2022-11-28",
      },
      body: JSON.stringify({ ref: env.GITHUB_BRANCH || "main", inputs }),
      signal: AbortSignal.timeout(20000),
      redirect: "manual",
    },
  );
  if (response.status !== 204) {
    let detail = "";
    try {
      const body = await response.json();
      const message = String(body.message || "");
      if (message.includes("Resource not accessible")) detail = " Check repository access and Actions: write on the token.";
      else if (message.includes("rate limit")) detail = " GitHub API rate limit reached.";
      else if (message.includes("Bad credentials")) detail = " Token is invalid or expired.";
    } catch { /* Do not log arbitrary response bodies or credentials. */ }
    throw new Error(`GitHub dispatch failed (HTTP ${response.status}).${detail}`);
  }
  console.log(JSON.stringify({ accepted: true, mode, slot, scheduled_at: at.toISOString() }));
  return { accepted: true, mode, slot };
}

export default {
  async scheduled(controller, env) {
    return dispatch(controller, env);
  },
  // A public HTTP request must never be able to publish a channel post.
  fetch() {
    return new Response("HF Scout scheduler; no public publishing endpoint.", { status: 404 });
  },
};
