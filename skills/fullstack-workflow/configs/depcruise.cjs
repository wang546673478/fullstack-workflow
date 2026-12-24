/** @type {import('dependency-cruiser').IConfiguration} */
// Immutable Control-Plane Frontend DAG & 3-Tier Topology Baseline (TS 5/6/7 + SWC safe)
// Note: Do NOT add `preCompilationOnly: false` — under TypeScript 7 + SWC without TS compiler API,
// `preCompilationOnly` is undefined on all edges, which silently blinds `no-circular`!
module.exports = {
  forbidden: [
    {
      name: "no-circular",
      severity: "error",
      from: {},
      to: { circular: true }
    },
    {
      name: "no-cross-feature-imports",
      severity: "error",
      from: { path: "(^|/)src/features/([^/]+)/" },
      to: { path: "(^|/)src/features/", pathNot: "(^|/)src/features/$2/" }
    },
    {
      name: "peers-must-not-import-shell",
      severity: "error",
      from: { path: "(^|/)src/(features|components|services|shared|locales|styles)/" },
      to: { path: "(^|/)src/(app|pages)/" }
    },
    {
      name: "core-must-not-import-features-or-shell",
      severity: "error",
      from: { path: "(^|/)src/(shared|services|components/ui|styles|locales)/" },
      to: { path: "(^|/)src/(features|app|pages)/" }
    }
  ],
  options: {
    doNotFollow: { path: "node_modules" },
    parser: "swc"
  }
};
