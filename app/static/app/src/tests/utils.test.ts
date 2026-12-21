import { describe, it, expect, beforeEach } from "bun:test";
import {
    highlightMatch,
    addWordBreakOpportunities,
    slugify,
    escapeString,
    showMessage,
} from "../utils/utils";

function render(fragment) {
    const container = document.createElement("div");
    container.append(fragment);
    return container;
}

describe("highlightMatch", () => {
    it("returns null if content is null", () => {
        expect(highlightMatch(null, "test")).toBeNull();
    });

    it("wraps matches with <span class='search-highlight'>", () => {
        const container = render(
            highlightMatch("Hello world, hello!", "hello"),
        );

        const spans = container.querySelectorAll("span.search-highlight");
        expect([...spans].map((s) => s.textContent)).toEqual([
            "Hello",
            "hello",
        ]);
        expect(container.textContent).toBe("Hello world, hello!");
        expect(container.innerHTML).toBe(
            '<span class="search-highlight">Hello</span> world, <span class="search-highlight">hello</span>!',
        );
    });

    it("treats markup in content as plain text instead of parsing it", () => {
        const content = "<div>hello</div>";
        const container = render(highlightMatch(content, "div"));

        // No elements were created from the content, only our highlight spans
        expect(container.querySelector("div")).toBeNull();
        expect(container.textContent).toBe(content);

        const spans = container.querySelectorAll("span.search-highlight");
        expect([...spans].map((s) => s.textContent)).toEqual(["div", "div"]);
    });

    it("does not execute or create elements from injected HTML", () => {
        const content = '<img src=x onerror="alert(1)"> hello';
        const container = render(highlightMatch(content, "hello"));

        expect(container.querySelector("img")).toBeNull();
        expect(container.textContent).toBe(content);
    });

    it("matches regex metacharacters in the query literally", () => {
        const container = render(
            highlightMatch("price (USD) is 5.00", "(USD)"),
        );

        const spans = container.querySelectorAll("span.search-highlight");
        expect([...spans].map((s) => s.textContent)).toEqual(["(USD)"]);

        const dot = render(highlightMatch("a.b axb", "a.b"));
        expect(dot.querySelectorAll("span.search-highlight")).toHaveLength(1);
    });

    it("returns the text unchanged when the query is empty", () => {
        const container = render(highlightMatch("Hello world", ""));

        expect(container.querySelector(".search-highlight")).toBeNull();
        expect(container.textContent).toBe("Hello world");
    });

    it("returns the text unchanged when there are no matches", () => {
        const container = render(highlightMatch("Hello world", "xyz"));

        expect(container.querySelector(".search-highlight")).toBeNull();
        expect(container.textContent).toBe("Hello world");
    });
});

describe("addWordBreakOpportunities", () => {
    it("returns null if content is null", () => {
        expect(addWordBreakOpportunities(null, "test")).toBeNull();
    });

    it("adds <wbr> after matches", () => {
        const result = addWordBreakOpportunities(
            "Hello world, hello!",
            "hello",
        );
        expect(result).toBe("Hello<wbr> world, hello<wbr>!");
    });

    it("ignores matches inside HTML tags", () => {
        const content = "<span>hello</span>";
        expect(addWordBreakOpportunities(content, "span")).toBe(content);
    });
});

describe("slugify", () => {
    it("converts text to lowercase, replaces spaces and dots, removes special chars", () => {
        expect(slugify("Hello World!")).toBe("hello-world");
        expect(slugify("Multiple   spaces...here")).toBe(
            "multiple-spaces-here",
        );
        expect(slugify("Clean#this@up")).toBe("cleanthisup");
    });

    it("handles multiple hyphens correctly", () => {
        expect(slugify("hello---world")).toBe("hello-world");
    });
});

describe("escapeString", () => {
    it("escapes regex special characters", () => {
        expect(escapeString("file.name")).toBe("file\\.name");
        expect(escapeString("a+b*c?")).toBe("a\\+b\\*c\\?");
        expect(escapeString("[hello]")).toBe("\\[hello\\]");
    });

    it("converts input to string if needed", () => {
        expect(escapeString(123)).toBe("123");
    });
});

describe("showMessage", () => {
    beforeEach(() => {
        document.body.innerHTML =
            '<div id="msg" class="alert">old content</div>';
    });

    it("renders the message with the default icon", () => {
        showMessage("msg", "Something happened");

        const container = document.getElementById("msg");
        expect(container.innerHTML).toContain("Something happened");
        expect(container.innerHTML).toContain(
            '<i class="fa fa-circle-exclamation">',
        );
    });

    it("uses a custom icon when provided", () => {
        showMessage("msg", "Hello", "fa-check");

        const container = document.getElementById("msg");
        expect(container.innerHTML).toContain('<i class="fa fa-check">');
        expect(container.innerHTML).not.toContain("fa-circle-exclamation");
    });
});
