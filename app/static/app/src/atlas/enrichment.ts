/**
 * Functional enrichment analysis page (GO terms and Pfam domains).
 */

import $ from "jquery";
import "ion-rangeslider";
window.$ = $;

import { getViewUrl } from "../utils/urls.ts";
import { showMessage } from "../utils/utils.ts";
import { getUserLists } from "./modals/list_editor.ts";

import { createEnrichmentTable } from "./tables/enrichment_table.ts";
import { createWordCloud } from "./plots/word_cloud.ts";
import { createSemanticSimilarityPlot } from "./plots/semantic_similarity.ts";

/**
 * Simplify multiple select values into a comma-separated string
 * and update form submission.
 */
export function handleFormSubmit(id, dataset) {
    // Simplify multiple select data into a single comma-separated value
    $("form").on("submit", function (e) {
        e.preventDefault();

        // Modify form URL
        const formData = new FormData(this);
        const url = new URL(e.target.action);
        for (const [key, value] of formData.entries()) {
            url.searchParams.set(key, value);
        }

        // Get values
        const multiple = ["gene_lists"];
        for (const i in multiple) {
            const param = multiple[i];
            const values = formData.getAll(param);
            url.searchParams.set(param, values.join(","));

            // Process values from user lists as hidden query parameters
            if (param == "gene_lists") {
                // Get genes from user lists
                const lists = getUserLists(`${id}_${param}`, dataset);
                const matches = lists.filter((list) =>
                    values.includes(list.name),
                );
                let genes = matches.flatMap((list) => list.items);

                // Get remaining lists
                const names = matches.flatMap((list) => list.name);
                const diff = values.filter((value) => !names.includes(value));
                genes = diff.concat(genes);

                // Set query parameter
                url.searchParams.set("genes", genes.join(","));
            }
        }

        // Maintain commas in query params
        const href = url.href.replaceAll("%2C", ",");
        window.location.href = href;
    });
}

/**
 * Latest enrichment results fetched from the API.
 */
let enrichmentResults = null;

/**
 * Add a download option to the "Export data" menu.
 *
 * Results come from a POST request, so there is no API URL to view or copy -
 * the menu item offers a client-side download of the fetched results.
 *
 * @param {string} dataset - Dataset slug used in the file name.
 */
function initEnrichmentExport(dataset) {
    if (document.querySelector('li[name="data_download_option"]')) return;

    const id = "enrichment";
    const clone = document.importNode(
        document.getElementById(`data_template_${id}`).content,
        true,
    );
    clone.querySelector("label").textContent = "Enrichment results";

    // View and copy-link buttons are URL-based - not applicable here
    clone.querySelector(`a[name="data_view_${id}"]`).remove();
    clone.querySelector(`a[name="data_link_${id}"]`).remove();
    clone.querySelector(`a[name="data_download_${id}"]`).onclick = () =>
        downloadEnrichmentResults(dataset);

    document.getElementById(`data_footer_${id}`).before(clone);
}

/**
 * Escape a single cell for delimited output.
 *
 * @param {*} value - Cell value.
 * @param {string} delimiter - Field delimiter.
 * @returns {string} Escaped cell text.
 */
function escapeCell(value, delimiter) {
    const text = value === null || value === undefined ? "" : String(value);
    if (
        text.includes(delimiter) ||
        text.includes('"') ||
        text.includes("\r") ||
        text.includes("\n")
    ) {
        return `"${text.replaceAll('"', '""')}"`;
    }
    return text;
}

/**
 * Serialize rows to delimited text (CSV/TSV), matching the server renderers:
 * minimal quoting for CSV, none for TSV.
 *
 * @param {Array} rows - Result rows.
 * @param {string} delimiter - Field delimiter.
 * @param {string[]} fields - Fields to export, in order.
 * @returns {string} Delimited text including a header row.
 */
function toDelimited(rows, delimiter, fields) {
    const lines = [fields.join(delimiter)];
    for (const row of rows) {
        const values = fields.map((f) =>
            row[f] === null || row[f] === undefined ? "" : String(row[f]),
        );
        const escaped =
            delimiter === "," ? values.map((v) => escapeCell(v, ",")) : values;
        lines.push(escaped.join(delimiter));
    }
    return lines.join("\n");
}

/**
 * Download the fetched enrichment results in the selected format.
 *
 * @param {string} dataset - Dataset slug used in the file name.
 */
function downloadEnrichmentResults(dataset) {
    if (!enrichmentResults) return;

    const format = $('input[name="data_format_enrichment"]:checked').val();
    let content;
    if (format === "json") {
        // Same as the raw API response
        content = JSON.stringify(enrichmentResults);
    } else {
        const delimiter = format === "tsv" ? "\t" : ",";
        const fields = [
            "namespace",
            "term",
            "name",
            "pvalue",
            "qvalue",
            "fold_enrichment",
            "query_hit_count",
            "background_hit_count",
            "depth",
        ];
        const rows = [...enrichmentResults.go, ...enrichmentResults.pfam];
        content = toDelimited(rows, delimiter, fields);
    }

    const blob = new Blob([content], {
        type: format === "json" ? "application/json" : "text/plain",
    });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `enrichment_${dataset}.${format}`;
    link.click();
    URL.revokeObjectURL(link.href);
}

export function prepareEnrichmentResults(species, dataset, genes) {
    const url = getViewUrl("rest:enrichment-list");
    const payload = { dataset: dataset, genes: genes.split(",") };

    fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
    })
        .then((res) => res.json())
        .then((data) => {
            // Throw data if it contains detail (server message from API errors)
            if (data.detail) throw data;
            const results = data;
            const go = results.filter((row) => row.namespace !== "Pfam");
            enrichmentResults = data;
            initEnrichmentExport(dataset);
            createSemanticSimilarityPlot("#semantic-plot", go);
            createWordCloud("#words-plot", results);
            createEnrichmentTable("enrichment", species, dataset, results);
        })
        .catch((err) => {
            console.error("Error loading enrichment data:", err);
            showMessage(
                "enrichment_plots",
                `Enrichment analysis failed: ${err.detail ?? err}`,
            );
        });
}
