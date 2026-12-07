/**
 * Use bun to minimize and compile external assets.
 */

// CSS imports
import "bootstrap/dist/css/bootstrap.min.css";
import "@fortawesome/fontawesome-free/css/all.min.css";
import "datatables.net-bs5/css/dataTables.bootstrap5.min.css";
import "datatables.net-columncontrol-bs5/css/columnControl.bootstrap5.min.css";
import "datatables.net-select-bs5/css/select.bootstrap5.min.css";
import "datatables.net-responsive-bs5/css/responsive.bootstrap5.min.css";
import "ion-rangeslider/css/ion.rangeSlider.min.css";
import "tom-select/dist/css/tom-select.bootstrap5.min.css";
import "phylotree/dist/phylotree.css";

// Local CSS imports
import "./styles/phylotree.css";

// Fonts
import "@fontsource/rubik"; // Rubik typeface

// Enable tooltips and popovers
import { enableTooltipsAndPopovers } from "./utils/tooltips.ts";
enableTooltipsAndPopovers();

// Render Mermaid diagrams
import mermaid from "mermaid";
mermaid.initialize({ startOnLoad: true, theme: "neutral" });
