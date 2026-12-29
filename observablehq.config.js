// The layout and chrome are the kit's (src/kit/); this file says which dashboard
// this is. The site is static: `npm run build` writes dist/. Every link
// Framework generates is relative, so the same build works at the root of a
// host and under a path prefix. The addresses under `about` are the exception:
// search engines need them absolute, so a dashboard of your own changes `site`
// here and SITE in scripts/write_text.py.
import {dashboardConfig} from "./src/kit/config.js";

const site = "https://quality.exagrow.com";
const description = "Every Uber and Lyft trip in New York City, month by month: trips, fares, driver pay, and wait times from TLC records, with data quality checks built in.";

export default dashboardConfig({
  title: "NYC Rideshare Data Quality",
  dataCredit: 'NYC Taxi &amp; Limousine Commission trip records. <a href="https://quality.exagrow.com/index.md">Read it as text</a>',
  about: {
    site,
    image: "/og.jpg",
    pages: {
      "/index": {description, markdown: "/index.md"},
      "/data-quality": {
        description: "A data quality scorecard for New York City’s Uber and Lyft trip records: rules in eight dimensions, from accuracy to validity, run on every trip.",
        markdown: "/data-quality.md"
      },
      "/ui-reference": {description: "A short reference to common interface components: what each is called, what it is for, and a working example to try."}
    },
    data: {
      "@context": "https://schema.org",
      "@type": "Dataset",
      name: "NYC rideshare operations and data quality, by month",
      description,
      url: `${site}/`,
      isBasedOn: "https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page",
      spatialCoverage: "New York City",
      creator: {"@type": "Organization", name: "Exagrow", url: "https://exagrow.com"},
      license: "https://github.com/Exagrow/data-quality-dashboard/blob/prod/LICENSE.md",
      isAccessibleForFree: true,
      distribution: [
        {"@type": "DataDownload", encodingFormat: "application/json", contentUrl: `${site}/data/monthly.json`},
        {"@type": "DataDownload", encodingFormat: "application/json", contentUrl: `${site}/data/quality.json`},
        {"@type": "DataDownload", encodingFormat: "text/markdown", contentUrl: `${site}/index.md`}
      ]
    }
  }
});
