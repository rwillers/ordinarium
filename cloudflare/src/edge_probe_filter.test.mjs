import assert from "node:assert/strict";
import test from "node:test";

import {
  handleObviousProbe,
  probeCategory,
} from "./edge_probe_filter.ts";


test("rejects foreign server-side application probes", () => {
  assert.equal(
    probeCategory("/assets/file-uploader/server/php/index.php"),
    "foreign_server_extension",
  );
  assert.equal(probeCategory("/XMLRPC.PHP"), "foreign_server_extension");
  assert.equal(probeCategory("/shell.phtml/execute"), "foreign_server_extension");
});


test("rejects sensitive dot paths and foreign platform probes", () => {
  assert.equal(probeCategory("/.env"), "sensitive_dot_path");
  assert.equal(probeCategory("/.git/config"), "sensitive_dot_path");
  assert.equal(probeCategory("/wp-admin/install"), "foreign_platform_path");
  assert.equal(probeCategory("/phpMyAdmin/"), "foreign_platform_path");
  assert.equal(
    probeCategory("/vendor/phpunit/phpunit/src/Util/PHP/eval-stdin.php"),
    "foreign_server_extension",
  );
});


test("rejects encoded and malformed probe paths", () => {
  assert.equal(probeCategory("/%2eenv"), "sensitive_dot_path");
  assert.equal(probeCategory("/index%2ephp"), "foreign_server_extension");
  assert.equal(probeCategory("//wp-admin/install"), "foreign_platform_path");
  assert.equal(probeCategory("/%2Fphpmyadmin/"), "foreign_platform_path");
  assert.equal(probeCategory("/malformed%FFpath"), "malformed_path");
});


test("allows application and standards-based paths", () => {
  for (const path of [
    "/",
    "/services",
    "/service/123",
    "/page.php-safe",
    "/.well-known/security.txt",
    "/integrations/pco/callback",
  ]) {
    assert.equal(probeCategory(path), null, path);
  }
});


test("edge rejection is a quiet non-cacheable 404 with request correlation", () => {
  const response = handleObviousProbe(
    new Request("https://ordinarium.example/wp-login.php"),
    "request-id",
  );

  assert.equal(response.status, 404);
  assert.equal(response.headers.get("Cache-Control"), "private, no-store");
  assert.equal(response.headers.get("X-Ordinarium-Request-Id"), "request-id");
  assert.equal(response.body, null);
});


test("non-probe requests continue to normal edge routing", () => {
  const response = handleObviousProbe(
    new Request("https://ordinarium.example/services"),
    "request-id",
  );

  assert.equal(response, null);
});

test("rejects the observed Gravity Forms upload probe before container routing", () => {
  for (const query of [
    "gf_page=upload",
    "gf_page=%75pload",
    "other=1&gf_page=upload",
    "gf_page=preview&gf_page=upload",
  ]) {
    const response = handleObviousProbe(
      new Request(`https://ordinarium.example/?${query}`),
      "probe-request",
    );
    assert.equal(response?.status, 404, query);
    assert.equal(response.headers.get("Cache-Control"), "private, no-store");
    assert.equal(response.headers.get("X-Ordinarium-Request-Id"), "probe-request");
  }
});

test("query probe rejection preserves ordinary homepage queries and application routes", () => {
  for (const path of [
    "/",
    "/?next=/services",
    "/?gf_page=preview",
    "/?gf_page=upload-safe",
    "/services?gf_page=upload",
    "/integrations/pco/callback?code=example&state=example",
  ]) {
    assert.equal(
      handleObviousProbe(new Request(`https://ordinarium.example${path}`), "request-id"),
      null,
      path,
    );
  }
});

test("CMS scans stop at the edge without blocking similar application paths", () => {
  for (const path of [
    "/wp-json/", "/WP-JSON", "/wp-json/wp/v2", "/administrator/",
    "/administrator/manifests/files/joomla.xml", "/readme.html",
    "/core/CHANGELOG.txt", "/%77p-json/",
  ]) {
    const response = handleObviousProbe(new Request("https://example.org" + path), "scan");
    assert.equal(response?.status, 404, path);
    assert.match(response.headers.get("Cache-Control"), /no-store/);
  }
  for (const path of ["/", "/login", "/wp-jsonish", "/administrators", "/core", "/docs/readme.html"]) {
    assert.equal(probeCategory(path), null, path);
  }
});

test("sensitive files and unsupported platform directories stop before routing", () => {
  for (const path of [
    "/.env", "/.env.production.local", "/config/.ENV.staging", "/%2Eaws/credentials",
    "/.ssh", "/home/.ssh/id_rsa", "/.git/config", "/.hg/store", "/.svn/entries",
    "/WP-ADMIN", "/wp-includes/js/", "/wp-content/uploads/", "/phpMyAdmin",
    "/vendor/phpunit/", "/ADMINER.PHP",
  ]) {
    const request = new Request("https://example.org" + path);
    const response = handleObviousProbe(request, "probe");
    assert.equal(response?.status, 404, path);
    assert.match(response.headers.get("Cache-Control"), /no-store/);
  }
});

test("probe boundaries preserve ordinary paths and query strings", () => {
  for (const path of [
    "/admin", "/api", "/login", "/health", "/.well-known/security.txt",
    "/.environment", "/.github", "/.awsome", "/.sshkeys", "/wp-admin-guide",
    "/wp-contentful", "/phpmyadministrator", "/vendor/phpunit-docs", "/?next=/.env",
  ]) {
    const request = new Request("https://example.org" + path);
    assert.equal(handleObviousProbe(request, "normal"), null, path);
  }
});
