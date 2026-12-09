/**
 * Utility JavaScript functions to get URLs.
 */

/**
 * Generate a URL for a given view.
 *
 * URL building:
 * - Define Base URLs in `app/templates/app/components/javascript_urls.html`.
 * - Provide parameters as key-value pairs: `{metacell: "17", species: "fox"}`.
 * - Matching placeholders (e.g. `METACELL_PLACEHOLDER`) are replaced with the
 *   corresponding values in the URL path.
 * - Remaining parameters are appended as query parameters (`?species=fox`).
 *
 * @param {string} view - View key to look up the base URL.
 * @param {Object} [params={}] - Key-value pairs as path and query parameters.
 * @returns {string} Constructed URL.
 */
export function getViewUrl(view, params = {}) {
    let url = window.APP_URLS[view];
    if (!url) throw new Error(`URL for view "${view}" not found in APP_URLS.`);

    // Normalize `{{id}}` token in external URLs to a placeholder
    if (view.startsWith("external:"))
        url = url.replace("{{id}}", "ID_PLACEHOLDER");

    // Find all placeholders
    const placeholders = url.match(/\b[A-Z0-9_]+_PLACEHOLDER\b/g) || [];

    // Replace placeholders with parameters (path parameters)
    for (const placeholder of placeholders) {
        const key = placeholder.replace("_PLACEHOLDER", "").toLowerCase();
        const value = params[key] ?? "";
        url = url.replace(placeholder, value);

        // Remove used parameter
        delete params[key];
    }

    // Append remaining parameters as query parameters
    let finalUrl = new URL(url, window.location.origin);
    for (const key in params) {
        const value = params[key];
        if (value != null) finalUrl.searchParams.append(key, value);
    }

    // Fix consecutive slashes to ignore placeholders with no value
    finalUrl.pathname = finalUrl.pathname.replace(/\/+/g, "/");

    // External URL templates are absolute; internal ones are site-relative paths
    if (url.startsWith("http")) return finalUrl.href;
    finalUrl = finalUrl.pathname + finalUrl.search + finalUrl.hash;
    finalUrl = finalUrl.replaceAll("%2C", ",");
    return finalUrl;
}

/**
 * Update a single URL query param without a page reload.
 *
 * @param {string} name - Param name.
 * @param {string} value - New value.
 * @param {string} [defaultValue] - Value that means "default" (param removed).
 * @param {boolean} [push=false] - Add a history entry (pushState) instead of replacing.
 */
export function setUrlParam(name, value, defaultValue, push = false) {
    const url = new URL(window.location);
    if (defaultValue !== undefined && value === defaultValue) {
        url.searchParams.delete(name);
    } else {
        url.searchParams.set(name, value);
    }

    // Avoid duplicate history entry
    if (push && url.href === window.location.href) return;
    window.history[push ? "pushState" : "replaceState"]({}, "", url);
}
