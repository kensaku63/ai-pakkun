#!/usr/bin/env node
import fs from "node:fs";
import readline from "node:readline";

const API_BASE = "https://api.kashika-20mile.com/api/v1";

const VIDEO_TYPE_ID_TO_LABEL = new Map([
  [1, "漫画"],
  [2, "人登場"],
  [4, "ナレーション"],
  [5, "BGMのみ"],
  [6, "60秒未満"],
  [7, "なし"],
]);
const VIDEO_TYPE_LABEL_TO_ID = new Map([...VIDEO_TYPE_ID_TO_LABEL].map(([id, label]) => [label, id]));
const MANGA_ARTICLE_TRANSITION_TYPE = "漫画記事LP";
const AD_OBJECTIVE_LABEL_TO_VALUE = new Map([
  ["獲得", "ACQUISITION"],
  ["認知", "AWARENESS"],
  ["ACQUISITION", "ACQUISITION"],
  ["AWARENESS", "AWARENESS"],
]);

const args = process.argv.slice(2);
const keyConfigPath = valueAfter("--key-config");

function valueAfter(flag) {
  const index = args.indexOf(flag);
  return index >= 0 ? args[index + 1] : undefined;
}

function getApiKey() {
  if (process.env.DPRO_API_KEY) {
    return process.env.DPRO_API_KEY;
  }

  if (keyConfigPath) {
    const raw = fs.readFileSync(keyConfigPath, "utf8");
    const parsed = JSON.parse(raw);
    const key = parsed?.mcpServers?.dpro?.headers?.["X-API-Key"];
    if (key) {
      return key;
    }
  }

  throw new Error("DPro API key not found. Set DPRO_API_KEY or pass --key-config.");
}

function sanitizeError(error) {
  const key = process.env.DPRO_API_KEY;
  const message = error?.message || String(error);
  return key ? message.replaceAll(key, "[redacted]") : message;
}

function normalizeParams(params = {}) {
  const output = {};

  for (const [key, value] of Object.entries(params)) {
    if (value === undefined || value === null || value === "") {
      continue;
    }
    if (Array.isArray(value)) {
      output[key] = value.join(",");
    } else if (typeof value === "boolean") {
      output[key] = value ? "true" : "false";
    } else {
      output[key] = String(value);
    }
  }

  return output;
}

function splitFilterValues(value) {
  const values = Array.isArray(value) ? value : [value];
  return values
    .flatMap((item) =>
      String(item ?? "")
        .replace(/^in:/, "")
        .split(","),
    )
    .map((item) => item.trim())
    .filter(Boolean);
}

function normalizeVideoTypeIds(value, fieldName) {
  const ids = [];
  for (const token of splitFilterValues(value)) {
    if (/^\d+$/.test(token)) {
      ids.push(Number(token));
      continue;
    }
    const id = VIDEO_TYPE_LABEL_TO_ID.get(token);
    if (id) {
      ids.push(id);
      continue;
    }
    throw new Error(
      `Unknown DPro ${fieldName}: ${token}. Use video_type_ids or one of ${[...VIDEO_TYPE_LABEL_TO_ID.keys()].join(", ")}.`,
    );
  }
  return [...new Set(ids)];
}

function labelsForVideoTypeIds(ids) {
  return ids.map((id) => VIDEO_TYPE_ID_TO_LABEL.get(id) || String(id));
}

function normalizeTransitionTypeLabels(value) {
  return splitFilterValues(value);
}

function normalizeAdObjective(value) {
  if (value === undefined || value === null || value === "") {
    return undefined;
  }
  const tokens = splitFilterValues(value);
  if (tokens.length === 0) {
    return undefined;
  }
  const normalizedTokens = tokens.map((token) => {
    const direct = AD_OBJECTIVE_LABEL_TO_VALUE.get(token);
    if (direct) return direct;
    const upper = token.toUpperCase();
    return AD_OBJECTIVE_LABEL_TO_VALUE.get(upper) || upper;
  });
  return normalizedTokens.length === 1 ? normalizedTokens[0] : `in:${normalizedTokens.join(",")}`;
}

function applyAdObjectiveAlias(normalized, warnings) {
  const hadLabelAlias = normalized.ad_objective_label !== undefined;
  const rawObjective = normalized.ad_objective_label ?? normalized.ad_objective;
  const normalizedAdObjective = normalizeAdObjective(rawObjective);
  delete normalized.ad_objective_label;
  if (!normalizedAdObjective) {
    return undefined;
  }
  if (hadLabelAlias || String(normalized.ad_objective ?? "") !== normalizedAdObjective) {
    warnings.push("ad_objective was normalized from DPro objective label only; transition_type, CTA, LP shape, or URL are not used to infer acquisition.");
  }
  normalized.ad_objective = normalizedAdObjective;
  return normalizedAdObjective;
}

function mangaReferenceKind(row) {
  const isMangaVideo = String(row?.video_type ?? "") === "漫画";
  const isMangaArticleTransition = String(row?.transition_type ?? "") === MANGA_ARTICLE_TRANSITION_TYPE;
  if (isMangaVideo && isMangaArticleTransition) return "both";
  if (isMangaVideo) return "manga_video_ad";
  if (isMangaArticleTransition) return "manga_article_lp_transition";
  return "excluded";
}

function normalizeItemQueryParams(params = {}) {
  const normalized = { ...params };
  const warnings = [];
  const videoTypeIds = [
    ...normalizeVideoTypeIds(normalized.video_type_ids, "video_type_ids"),
    ...normalizeVideoTypeIds(normalized.video_type_label, "video_type_label"),
    ...normalizeVideoTypeIds(normalized.video_type, "video_type"),
  ];
  const uniqueVideoTypeIds = [...new Set(videoTypeIds)];
  const transitionTypeLabels = normalizeTransitionTypeLabels(normalized.transition_type_label);
  const annotateMangaReference =
    Boolean(normalized.annotate_manga_reference) || uniqueVideoTypeIds.length > 0 || transitionTypeLabels.length > 0;
  const normalizedAdObjective = applyAdObjectiveAlias(normalized, warnings);

  if (transitionTypeLabels.length > 0) {
    warnings.push("transition_type_label is applied as a post-filter. Use transition_type_id for API-level filtering if the ID is known.");
  }

  delete normalized.video_type_ids;
  delete normalized.video_type_label;
  delete normalized.transition_type_label;
  delete normalized.annotate_manga_reference;

  if (uniqueVideoTypeIds.length > 0) {
    normalized.video_type = `in:${uniqueVideoTypeIds.join(",")}`;

    if (normalized.app_id === undefined || normalized.app_id === null || normalized.app_id === "") {
      normalized.app_id = 1;
      warnings.push("app_id was set to 1 because DPro video_type filters apply to YouTube only.");
    } else if (String(normalized.app_id) !== "1") {
      throw new Error("DPro video_type filters apply to YouTube only. Use app_id=1.");
    }

    if (normalized.media_type === undefined || normalized.media_type === null || normalized.media_type === "") {
      normalized.media_type = "video";
      warnings.push("media_type was set to video because video_type filters apply to video creatives.");
    } else if (String(normalized.media_type) !== "video") {
      throw new Error("DPro video_type filters apply to video creatives only. Use media_type=video.");
    }
  }

  return {
    params: normalized,
    audit: {
      requested_video_type_ids: uniqueVideoTypeIds,
      requested_video_type_labels: labelsForVideoTypeIds(uniqueVideoTypeIds),
      requested_transition_type_labels: transitionTypeLabels,
      normalized_ad_objective: normalizedAdObjective,
      api_video_type: normalized.video_type,
      annotate_manga_reference: annotateMangaReference,
      warnings,
    },
  };
}

function normalizeTransitionUrlItemQueryParams(params = {}) {
  const normalized = { ...params };
  const transitionTypeLabels = normalizeTransitionTypeLabels(normalized.transition_type_label);
  const warnings = [];
  const annotateMangaReference = Boolean(normalized.annotate_manga_reference) || transitionTypeLabels.length > 0;

  if (transitionTypeLabels.length > 0) {
    warnings.push("transition_type_label is applied as a post-filter. Use transition_type_id for API-level filtering if the ID is known.");
  }

  delete normalized.transition_type_label;
  delete normalized.annotate_manga_reference;

  return {
    params: normalized,
    audit: {
      requested_video_type_ids: [],
      requested_video_type_labels: [],
      requested_transition_type_labels: transitionTypeLabels,
      annotate_manga_reference: annotateMangaReference,
      warnings,
    },
  };
}

function applyItemPostFilters(payload, audit) {
  if (
    (audit.requested_video_type_labels || []).length === 0 &&
    (audit.requested_transition_type_labels || []).length === 0 &&
    !audit.annotate_manga_reference
  ) {
    return payload;
  }

  const arrayKey = Array.isArray(payload)
    ? null
    : ["items", "results", "data"].find((key) => Array.isArray(payload?.[key]));
  const rows = Array.isArray(payload) ? payload : arrayKey ? payload[arrayKey] : null;
  if (!rows) {
    return payload;
  }

  const videoLabels = audit.requested_video_type_labels || [];
  const transitionLabels = audit.requested_transition_type_labels || [];
  const exclusions = {};
  const filtered = [];

  for (const row of rows) {
    const annotated = audit.annotate_manga_reference ? { ...row, reference_kind: mangaReferenceKind(row) } : row;
    const rowVideoType = String(row?.video_type ?? "");
    const rowTransitionType = String(row?.transition_type ?? "");

    if (videoLabels.length > 0 && !videoLabels.includes(rowVideoType)) {
      exclusions.video_type_mismatch = (exclusions.video_type_mismatch || 0) + 1;
      continue;
    }
    if (transitionLabels.length > 0 && !transitionLabels.includes(rowTransitionType)) {
      exclusions.transition_type_mismatch = (exclusions.transition_type_mismatch || 0) + 1;
      continue;
    }

    filtered.push(annotated);
  }

  const filterAudit = {
    ...audit,
    pre_filter_count: rows.length,
    post_filter_count: filtered.length,
    excluded_count: rows.length - filtered.length,
    exclusion_counts: exclusions,
    note:
      "video_type labels such as 漫画 are normalized to DPro API ID filters such as video_type=in:1, then verified again by post-filtering.",
  };

  if (Array.isArray(payload)) {
    return { items: filtered, _dpro_filter_audit: filterAudit };
  }
  return { ...payload, [arrayKey]: filtered, _dpro_filter_audit: filterAudit };
}

async function dproGet(path, params = {}) {
  const url = new URL(`${API_BASE}${path}`);
  for (const [key, value] of Object.entries(normalizeParams(params))) {
    url.searchParams.set(key, value);
  }

  const response = await fetch(url, {
    headers: {
      Accept: "application/json",
      "X-API-Key": getApiKey(),
    },
  });

  const text = await response.text();
  if (!response.ok) {
    throw new Error(`DPro REST ${response.status} ${response.statusText}: ${text.slice(0, 500)}`);
  }

  try {
    return JSON.parse(text);
  } catch {
    return { text };
  }
}

async function dproPost(path, body = {}) {
  const response = await fetch(`${API_BASE}${path}`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
      "X-API-Key": getApiKey(),
    },
    body: JSON.stringify(normalizeBody(body)),
  });

  const text = await response.text();
  if (!response.ok) {
    throw new Error(`DPro REST ${response.status} ${response.statusText}: ${text.slice(0, 500)}`);
  }

  try {
    return JSON.parse(text);
  } catch {
    return { text };
  }
}

function normalizeBody(body = {}) {
  const output = {};
  for (const [key, value] of Object.entries(body)) {
    if (value === undefined || value === null || value === "") {
      continue;
    }
    output[key] = value;
  }
  return output;
}

async function fetchJsonCandidate(paths) {
  const failures = [];
  for (const path of paths) {
    try {
      return await dproGet(path);
    } catch (error) {
      failures.push(`${path}: ${sanitizeError(error)}`);
    }
  }

  throw new Error(`All DPro transition URL candidates failed. ${failures.join(" | ")}`);
}

async function fetchReadablePage(url, options = {}) {
  const response = await fetch(url, {
    headers: {
      Accept: "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
      "User-Agent": "Mozilla/5.0 (compatible; DProMcpBridge/0.1)",
    },
    redirect: "follow",
  });

  const html = await response.text();
  if (!response.ok) {
    throw new Error(`Page fetch ${response.status} ${response.statusText}: ${html.slice(0, 500)}`);
  }

  return extractPageText(html, response.url || url, options);
}

function decodeHtml(text) {
  return text
    .replace(/&nbsp;/g, " ")
    .replace(/&amp;/g, "&")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'");
}

function extractPageText(html, finalUrl, options = {}) {
  const title = decodeHtml(html.match(/<title[^>]*>([\s\S]*?)<\/title>/i)?.[1] || "").trim();
  const description =
    decodeHtml(
      html.match(/<meta[^>]+name=["']description["'][^>]+content=["']([^"']*)["'][^>]*>/i)?.[1] ||
        html.match(/<meta[^>]+content=["']([^"']*)["'][^>]+name=["']description["'][^>]*>/i)?.[1] ||
        "",
    ).trim();

  const images = [];
  const imagePattern = /<img\b[^>]*>/gi;
  for (const match of html.matchAll(imagePattern)) {
    const tag = match[0];
    const src = tag.match(/\bsrc=["']([^"']+)["']/i)?.[1];
    const alt = tag.match(/\balt=["']([^"']*)["']/i)?.[1] || "";
    if (src) {
      images.push({ src, alt: decodeHtml(alt).trim() });
    }
  }

  const text = decodeHtml(
    html
      .replace(/<script\b[\s\S]*?<\/script>/gi, " ")
      .replace(/<style\b[\s\S]*?<\/style>/gi, " ")
      .replace(/<noscript\b[\s\S]*?<\/noscript>/gi, " ")
      .replace(/<!--[\s\S]*?-->/g, " ")
      .replace(/<br\s*\/?>/gi, "\n")
      .replace(/<\/(p|div|section|article|h1|h2|h3|h4|li|tr)>/gi, "\n")
      .replace(/<[^>]+>/g, " ")
      .replace(/[ \t]+/g, " ")
      .replace(/\n\s+/g, "\n")
      .replace(/\n{3,}/g, "\n\n"),
  ).trim();

  const maxChars = Number(options.max_chars || 0);
  const returnedText = maxChars > 0 && text.length > maxChars ? text.slice(0, maxChars) : text;

  return {
    source: "direct_page_fetch",
    url: finalUrl,
    title,
    description,
    text_length: text.length,
    text_truncated: returnedText.length < text.length,
    text: returnedText,
    images,
  };
}

function firstArray(payload) {
  if (Array.isArray(payload)) {
    return payload;
  }
  for (const key of ["results", "items", "data"]) {
    if (Array.isArray(payload?.[key])) {
      return payload[key];
    }
  }
  return [];
}

async function readTransitionUrlTextContent(params = {}) {
  const id = params.transition_url_id || params.id;
  const directUrl = params.url || params.transition_url;

  if (directUrl) {
    return fetchReadablePage(directUrl, params);
  }

  if (!id) {
    throw new Error("Provide transition_url_id, id, or url.");
  }

  const detail = await fetchJsonCandidate([
    `/transition_urls/${encodeURIComponent(id)}/text_content`,
    `/transition_urls/${encodeURIComponent(id)}/text-content`,
    `/transition_urls/${encodeURIComponent(id)}/text`,
    `/transition_urls/${encodeURIComponent(id)}`,
  ]);

  const url =
    detail?.url ||
    detail?.transition_url ||
    detail?.transitionUrl ||
    firstArray(detail)[0]?.url ||
    firstArray(detail)[0]?.transition_url;

  if (!url) {
    return detail;
  }

  const readable = await fetchReadablePage(url, params);
  return {
    dpro_transition_url: detail,
    ...readable,
  };
}

const tools = [
  {
    name: "search_genres_api_v1_genres_get",
    description: "Search DPro genre catalog through the DPro REST API.",
    inputSchema: {
      type: "object",
      properties: {
        genre_name: { type: "string" },
        limit: { type: "integer", minimum: 1, maximum: 100 },
        next: { type: "string" },
      },
    },
    handler: (params) => dproGet("/genres", params),
  },
  {
    name: "read_apps_api_v1_apps_get",
    description: "List DPro advertising apps/platforms. This endpoint is present in the supplemental /api/v1/openapi.json spec.",
    inputSchema: {
      type: "object",
      properties: {},
    },
    handler: () => dproGet("/apps"),
  },
  {
    name: "search_products_with_relevance_api_v1_products_get",
    description: "Search DPro products through the DPro REST API. keyword/offset are bridge compatibility params and are not documented in the Redoc target spec.",
    inputSchema: {
      type: "object",
      properties: {
        genre_id: { type: "integer" },
        product_name: { type: "string" },
        keyword: { type: "string" },
        limit: { type: "integer", minimum: 1, maximum: 100 },
        offset: { type: "integer", minimum: 0 },
        next: { type: "string" },
        sort: { type: "string" },
      },
    },
    handler: (params) => dproGet("/products", params),
  },
  {
    name: "get_items_by_rds_api_v1_items_get",
    description: "Fetch DPro creative records through the DPro REST API.",
    inputSchema: {
      type: "object",
      properties: {
        limit: { type: "integer", minimum: 1, maximum: 100 },
        offset: { type: "integer", minimum: 0 },
        next: { type: "string" },
        interval: { type: "integer" },
        to_date: { type: "string" },
        sort: { type: "string" },
        keyword: { type: "string" },
        genre_id: { type: "integer" },
        product_id: { type: "integer" },
        item_id: { type: ["integer", "string"] },
        app_id: { type: "integer" },
        advertiser_id: { type: "integer" },
        advertiser_name: { type: "string" },
        media_type: { type: "string" },
        join_method: { type: "string" },
        transition_type_id: { type: "integer" },
        transition_type_label: { type: ["string", "array"], items: { type: "string" } },
        is_affiliate: { type: "boolean" },
        keyword_logic: { type: "string", enum: ["and", "or"] },
        manage_id: { type: "string" },
        transition_url: { type: "string" },
        transition_url_id: { type: ["integer", "string"] },
        ad_sentence: { type: "string" },
        ad_start_sentence: { type: "string" },
        ad_all_sentence: { type: "string" },
        production_url: { type: "string" },
        duration: { type: "string" },
        creation_time: { type: "string" },
        end_time: { type: "string" },
        streaming_period: { type: "string" },
        play_count: { type: "string" },
        prev_play_count: { type: "string" },
        play_count_difference: { type: "string" },
        digg_count: { type: "string" },
        prev_digg_count: { type: "string" },
        digg_count_difference: { type: "string" },
        digg_rate: { type: "string" },
        cost: { type: "string" },
        prev_cost: { type: "string" },
        cost_difference: { type: "string" },
        bgm: { type: "string" },
        narration: { type: "string" },
        video_type: { type: "string" },
        video_type_label: { type: ["string", "array"], items: { type: "string" } },
        video_type_ids: { type: "array", items: { type: ["integer", "string"] } },
        annotate_manga_reference: { type: "boolean" },
        streaming_app_id: { type: "string" },
        video_shape: { type: "string" },
        streaming_service: { type: "string" },
        account_id: { type: "string" },
        account_name: { type: "string" },
        account_url: { type: "string" },
        account_type_id: { type: "string" },
        product_type_id: { type: "string" },
        collector_job: { type: "string" },
        collector_sex: { type: "string" },
        collector_age: { type: "string" },
        collector_city: { type: "string" },
        collector_device: { type: "string" },
        asset_count: { type: "string" },
        created_at: { type: "string" },
        category_id: { type: "string" },
        ad_objective: { type: "string" },
        ad_objective_label: { type: "string", enum: ["獲得", "認知", "ACQUISITION", "AWARENESS"] },
      },
    },
    handler: async (params) => {
      const { params: normalizedParams, audit } = normalizeItemQueryParams(params);
      const payload = await dproGet("/items", normalizedParams);
      return applyItemPostFilters(payload, audit);
    },
  },
  {
    name: "get_target_sales_lists_api_v1_sales_lists_post",
    description: "Fetch DPro advertiser sales-list records by corporate numbers.",
    inputSchema: {
      type: "object",
      required: ["corporate_numbers"],
      properties: {
        corporate_numbers: { type: "array", items: { type: "string" }, minItems: 1, maxItems: 100 },
        interval: { type: "integer", minimum: 2, maximum: 30 },
        to_date: { type: "string" },
        cost_difference: { type: "string" },
      },
    },
    handler: (params) => dproPost("/sales_lists", params),
  },
  {
    name: "read_transition_url_item_statistics_api_v1_transition_urls_items_get",
    description:
      "Read transition URL aggregate statistics. This supplemental endpoint uses keyset pagination via the returned next cursor.",
    inputSchema: {
      type: "object",
      properties: {
        interval: { type: "integer", minimum: 2, maximum: 30 },
        to_date: { type: "string" },
        app_id: { type: ["integer", "string"] },
        is_affiliate: { type: "boolean" },
        media_type: { type: "string" },
        product_id: { type: ["integer", "string"] },
        genre_id: { type: ["integer", "string"] },
        transition_type_id: { type: ["integer", "string"] },
        transition_type_label: { type: ["string", "array"], items: { type: "string" } },
        annotate_manga_reference: { type: "boolean" },
        limit: { type: "integer", minimum: 1, maximum: 1000 },
        next: { type: "string" },
        sort: { type: "string" },
      },
    },
    handler: async (params) => {
      const { params: normalizedParams, audit } = normalizeTransitionUrlItemQueryParams(params);
      const payload = await dproGet("/transition_urls/items", normalizedParams);
      return applyItemPostFilters(payload, audit);
    },
  },
  {
    name: "read_transition_url_statistics_api_v1_transition_urls__transition_url_id__statistics_get",
    description:
      "Read cost/cost_difference history for one DPro transition_url_id. This endpoint is documented in supplemental /api/v1/openapi.json.",
    inputSchema: {
      type: "object",
      required: ["transition_url_id"],
      properties: {
        transition_url_id: { type: ["integer", "string"] },
        interval: { type: "integer", minimum: 2, maximum: 30 },
        to_date: { type: "string" },
        app_id: { type: ["integer", "string"] },
        is_affiliate: { type: "boolean" },
        media_type: { type: "string" },
        product_id: { type: ["integer", "string"] },
        genre_id: { type: ["integer", "string"] },
        transition_type_id: { type: ["integer", "string"] },
      },
    },
    handler: ({ transition_url_id, ...params }) => dproGet(`/transition_urls/${encodeURIComponent(transition_url_id)}/statistics`, params),
  },
  {
    name: "search_transition_urls_api_v1_transition_urls_get",
    description: "Search DPro transition URLs through the DPro REST API. This path is best-effort and undocumented in the Redoc target spec.",
    inputSchema: {
      type: "object",
      properties: {
        id: { type: "integer" },
        url: { type: "string" },
        transition_type_id: { type: "integer" },
        limit: { type: "integer", minimum: 1, maximum: 100 },
        offset: { type: "integer", minimum: 0 },
        next: { type: "string" },
      },
    },
    handler: (params) => dproGet("/transition_urls", params),
  },
  {
    name: "read_transition_url_text_content_api_v1_transition_urls",
    description:
      "Read article LP text from a DPro transition URL id or direct URL. Falls back to fetching and extracting the live page text.",
    inputSchema: {
      type: "object",
      properties: {
        transition_url_id: { type: ["integer", "string"] },
        id: { type: ["integer", "string"] },
        url: { type: "string" },
        transition_url: { type: "string" },
        max_chars: { type: "integer", minimum: 1 },
      },
    },
    handler: readTransitionUrlTextContent,
  },
];

const toolMap = new Map(tools.map((tool) => [tool.name, tool]));

function respond(id, result) {
  process.stdout.write(`${JSON.stringify({ jsonrpc: "2.0", id, result })}\n`);
}

function respondError(id, code, message) {
  process.stdout.write(`${JSON.stringify({ jsonrpc: "2.0", id, error: { code, message } })}\n`);
}

async function handleMessage(message) {
  if (!message || typeof message !== "object") {
    return;
  }

  const { id, method, params } = message;
  const isNotification = id === undefined || id === null;

  try {
    if (method === "initialize") {
      respond(id, {
        protocolVersion: "2024-11-05",
        capabilities: { tools: {} },
        serverInfo: { name: "dpro-rest-mcp-bridge", version: "0.1.0" },
      });
      return;
    }

    if (method === "notifications/initialized" || method?.startsWith("notifications/")) {
      return;
    }

    if (method === "ping") {
      if (!isNotification) respond(id, {});
      return;
    }

    if (method === "tools/list") {
      respond(id, {
        tools: tools.map(({ name, description, inputSchema }) => ({
          name,
          description,
          inputSchema,
        })),
      });
      return;
    }

    if (method === "tools/call") {
      const name = params?.name;
      const tool = toolMap.get(name);
      if (!tool) {
        respondError(id, -32602, `Unknown tool: ${name}`);
        return;
      }

      const result = await tool.handler(params?.arguments || {});
      respond(id, {
        content: [{ type: "text", text: JSON.stringify(result, null, 2) }],
        structuredContent: result,
      });
      return;
    }

    if (!isNotification) {
      respondError(id, -32601, `Method not found: ${method}`);
    }
  } catch (error) {
    if (!isNotification) {
      respondError(id, -32000, sanitizeError(error));
    }
  }
}

async function runSelfTest(kind) {
  if (kind === "genres") {
    const payload = await dproGet("/genres", { limit: 3 });
    process.stdout.write(`${JSON.stringify(payload, null, 2)}\n`);
    return;
  }
  if (kind === "items") {
    const payload = await dproGet("/items", { limit: 3, sort: "cost-desc" });
    process.stdout.write(`${JSON.stringify(payload, null, 2)}\n`);
    return;
  }
  process.stderr.write("Usage: --self-test genres|items\n");
  process.exitCode = 2;
}

const selfTest = valueAfter("--self-test");
if (selfTest) {
  runSelfTest(selfTest).catch((error) => {
    process.stderr.write(`${sanitizeError(error)}\n`);
    process.exitCode = 1;
  });
} else {
  const rl = readline.createInterface({
    input: process.stdin,
    crlfDelay: Infinity,
  });

  rl.on("line", (line) => {
    const trimmed = line.trim();
    if (!trimmed) {
      return;
    }

    try {
      const message = JSON.parse(trimmed);
      void handleMessage(message);
    } catch (error) {
      respondError(null, -32700, sanitizeError(error));
    }
  });
}
