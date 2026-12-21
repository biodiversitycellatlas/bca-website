/**
 * Utility functions.
 */

/**
 * Highlights all occurrences of a query within a given text.
 * Wraps matches in a <span> with class 'search-highlight'.
 *
 * @param {string|null} content - Plain text to search within.
 * @param {string} query - Substring to highlight (matched literally, case-insensitive).
 * @returns {DocumentFragment|null} Fragment containing text nodes and highlight spans
 *   (or null if content is null).
 */
export function highlightMatch(content, query) {
    if (content === null) return null;

    const fragment = document.createDocumentFragment();

    if (!query) {
        fragment.append(content);
        return fragment;
    }

    // Escape regex metacharacters so the query is matched literally
    const escaped = query.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    const regex = new RegExp(escaped, "gi");

    let lastIndex = 0;
    for (const match of content.matchAll(regex)) {
        if (match.index > lastIndex) {
            fragment.append(content.slice(lastIndex, match.index));
        }
        const span = document.createElement("span");
        span.className = "search-highlight";
        span.textContent = match[0];
        fragment.append(span);
        lastIndex = match.index + match[0].length;
    }

    if (lastIndex < content.length) {
        fragment.append(content.slice(lastIndex));
    }

    return fragment;
}

/**
 * Inserts word break opportunities (`<wbr>`) after occurrences of a query string
 * within the provided content, ignoring matches inside HTML tags.
 *
 * @param {string|null} content - The text content in which to insert `<wbr>` tags.
 * @param {string} query - The substring to match and add word break opportunities after.
 * @returns {string|null} - The modified content with `<wbr>` inserted, or the original content if null.
 */
export function addWordBreakOpportunities(content, query) {
    if (content === null) return content;

    const regex = new RegExp(`(?<!<)(${query})(?![^<>]*>)`, "gi");
    return content.replace(regex, "$1<wbr>");
}

/**
 * Converts string into URL-friendly slug.
 *
 * @param {string} text - Text to slugify.
 * @returns {string} Slugified text.
 *
 * @example
 * slugify("Hello World!") // returns "hello-world"
 */
export function slugify(text) {
    return text
        .toString()
        .toLowerCase()
        .trim()
        .replace(/[\s.]+/g, "-") // Replace spaces and dots with -
        .replace(/[^\w-]+/g, "") // Remove all non-word chars
        .replace(/--+/g, "-"); // Replace multiple - with single -
}

/**
 * Escapes special characters in a string.
 *
 * @param {string} text - Text to escape.
 * @returns {string} Escaped string.
 *
 * @example
 * escapeRegex("file.name") // returns "file\\.name"
 */
export function escapeString(text) {
    return text.toString().replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); // Double backslash
}

/**
 * Renders an informational message inside a container element, replacing its content.
 *
 * @param {string} id - ID of the container element whose content is replaced.
 * @param {string} message - Message to display.
 * @param {string} [icon="fa-circle-exclamation"] - Font Awesome icon class.
 */
export function showMessage(id, message, icon = "fa-circle-exclamation") {
    const container = document.getElementById(id);
    container.innerHTML = `
        <p class="text-muted">
            <i class="fa ${icon}"></i>
            ${message}
        </p>
    `;
}
