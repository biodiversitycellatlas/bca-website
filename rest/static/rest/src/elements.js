// Loads the Stoplight Elements assets from jsDelivr, falling back to unpkg.
// The pinned version is rendered into the page by the schema view.
const ELEMENTS_VERSION = document.body.dataset.elementsVersion;
const CDNS = ["cdn.jsdelivr.net/npm", "unpkg.com"];

function assetUrls(fileName) {
    return CDNS.map((cdn) => `https://${cdn}/@stoplight/elements@${ELEMENTS_VERSION}/${fileName}`);
}

function showFallbackMessage() {
    document.getElementById("docs-fallback").hidden = false;
}

function loadScript(urls, index) {
    if (index === urls.length) {
        return showFallbackMessage();
    }
    const script = document.createElement("script");
    script.src = urls[index];
    script.onerror = () => {
        script.remove();
        loadScript(urls, index + 1);
    };
    document.head.append(script);
}

function loadStylesheet(urls, index) {
    if (index === urls.length) {
        return;
    }
    const link = document.createElement("link");
    link.rel = "stylesheet";
    link.href = urls[index];
    link.onerror = () => {
        link.remove();
        loadStylesheet(urls, index + 1);
    };
    document.head.append(link);
}

loadScript(assetUrls("web-components.min.js"));
loadStylesheet(assetUrls("styles.min.css"));
