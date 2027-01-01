# Copilot destination reference for the Debian runner

**Comparison data only, not SMAT configuration.** [Technology selection findings](stage-11-4-technology-selection.md#destination-and-redirect-review) · [Enforced tooling policy](../../smat/acquisition.py)

Source: GitHub Docs, [Copilot in the cloud recommended allowlist](https://docs.github.com/en/copilot/reference/copilot-allowlist-reference#copilot-in-the-cloud-recommended-allowlist),
retrieved 2026-12-31 UTC ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)).
This is the recommended **cloud agent** section, not the Copilot client,
sign-in or enterprise service lists. Reformatted and filtered to **196 entries
in 31 sections**. Kept every non-OS section for comparison. Of the Linux
package manager sections, kept only Debian, matching the [job image](../../smat/runner/Dockerfile)
observed in Sitekeep. Excluded Ubuntu, Fedora, CentOS, Alpine, Arch, SUSE,
Red Hat and the cross-distribution Common Package Sources. Review the OS
selection again for each new runner base, not the operator's host OS.

- **Do not paste this into an allowlist.** It contains two IP literals,
  six wildcards and five path-scoped entries. Never convert a path to a
  whole-host grant or infer that an infrastructure address is a public source.
  Even the 183 exact names include services unrelated to package retrieval.
- Fifteen of SMAT's 16 recommended tooling hosts appear literally here
  (12 of 13 before the [Node and npm control](stage-11-4-preflight.md#node-and-npm-control)).
  `dl.google.com`, used by the [Go control](stage-11-4-preflight.md#go-sdk-control),
  does not. A replacement would both expand access and lose a tested route.
- Refresh manually from the [source list](https://docs.github.com/en/copilot/reference/copilot-allowlist-reference.md):
  compare by section, report additions and removals, preserve path and
  wildcard notation, and review exact distribution routes separately. No
  automatic synchronization. Listing does not establish current reachability,
  publisher identity, a working install or authorization to contact a host.

## Reference entries

| GitHub section | Published entries |
| --- | --- |
| Azure Infrastructure: Metadata Service | `168.63.129.16` |
| Certificate Authorities: DigiCert | `crl3.digicert.com`, `crl4.digicert.com`, `ocsp.digicert.com` |
| Certificate Authorities: Symantec | `ts-crl.ws.symantec.com`, `ts-ocsp.ws.symantec.com`, `s.symcb.com`, `s.symcd.com` |
| Certificate Authorities: GeoTrust | `crl.geotrust.com`, `ocsp.geotrust.com` |
| Certificate Authorities: Thawte | `crl.thawte.com`, `ocsp.thawte.com` |
| Certificate Authorities: VeriSign | `crl.verisign.com`, `ocsp.verisign.com` |
| Certificate Authorities: GlobalSign | `crl.globalsign.com`, `ocsp.globalsign.com` |
| Certificate Authorities: SSL.com | `crls.ssl.com`, `ocsp.ssl.com` |
| Certificate Authorities: IdenTrust | `crl.identrust.com`, `ocsp.identrust.com` |
| Certificate Authorities: Sectigo | `crl.sectigo.com`, `ocsp.sectigo.com` |
| Certificate Authorities: UserTrust | `crl.usertrust.com`, `ocsp.usertrust.com` |
| Container Registries: Docker | `172.18.0.1`, `ghcr.io`, `registry.hub.docker.com`, `*.docker.io`, `*.docker.com`, `production.cloudflare.docker.com`, `auth.docker.io`, `quay.io`, `mcr.microsoft.com`, `gcr.io`, `public.ecr.aws` |
| GitHub: Content & API | `*.githubusercontent.com`, `raw.githubusercontent.com`, `objects.githubusercontent.com`, `lfs.github.com`, `github-cloud.githubusercontent.com`, `github-cloud.s3.amazonaws.com`, `codeload.github.com`, `scanning-api.github.com`, `api.mcp.github.com`, `uploads.github.com/copilot/chat/attachments/` |
| GitHub: Actions Artifact Storage | `productionresultssa0.blob.core.windows.net`, `productionresultssa1.blob.core.windows.net`, `productionresultssa2.blob.core.windows.net`, `productionresultssa3.blob.core.windows.net`, `productionresultssa4.blob.core.windows.net`, `productionresultssa5.blob.core.windows.net`, `productionresultssa6.blob.core.windows.net`, `productionresultssa7.blob.core.windows.net`, `productionresultssa8.blob.core.windows.net`, `productionresultssa9.blob.core.windows.net`, `productionresultssa10.blob.core.windows.net`, `productionresultssa11.blob.core.windows.net`, `productionresultssa12.blob.core.windows.net`, `productionresultssa13.blob.core.windows.net`, `productionresultssa14.blob.core.windows.net`, `productionresultssa15.blob.core.windows.net`, `productionresultssa16.blob.core.windows.net`, `productionresultssa17.blob.core.windows.net`, `productionresultssa18.blob.core.windows.net`, `productionresultssa19.blob.core.windows.net` |
| Programming Languages & Package Managers: C# / .NET | `nuget.org`, `dist.nuget.org`, `api.nuget.org`, `nuget.pkg.github.com`, `dotnet.microsoft.com`, `pkgs.dev.azure.com`, `builds.dotnet.microsoft.com`, `dotnetcli.blob.core.windows.net`, `nugetregistryv2prod.blob.core.windows.net`, `azuresearch-usnc.nuget.org`, `azuresearch-ussc.nuget.org`, `dc.services.visualstudio.com`, `dot.net`, `download.visualstudio.microsoft.com`, `dotnetcli.azureedge.net`, `ci.dot.net`, `www.microsoft.com`, `oneocsp.microsoft.com`, `www.microsoft.com/pkiops/crl/` |
| Programming Languages & Package Managers: Dart | `pub.dev`, `pub.dartlang.org`, `storage.googleapis.com/dart-archive/` |
| Programming Languages & Package Managers: Go | `go.dev`, `golang.org`, `proxy.golang.org`, `sum.golang.org`, `pkg.go.dev`, `goproxy.io`, `storage.googleapis.com/proxy-golang-org-prod/` |
| Programming Languages & Package Managers: Haskell | `haskell.org`, `*.hackage.haskell.org`, `get-ghcup.haskell.org`, `downloads.haskell.org` |
| Programming Languages & Package Managers: Java | `www.java.com`, `jdk.java.net`, `api.adoptium.net`, `adoptium.net`, `search.maven.org`, `maven.apache.org`, `repo.maven.apache.org`, `repo1.maven.org`, `maven.pkg.github.com`, `maven-central.storage-download.googleapis.com`, `maven.google.com`, `maven.oracle.com`, `jcenter.bintray.com`, `oss.sonatype.org`, `repo.spring.io`, `gradle.org`, `services.gradle.org`, `plugins.gradle.org`, `plugins-artifacts.gradle.org`, `repo.grails.org`, `download.eclipse.org`, `download.oracle.com` |
| Programming Languages & Package Managers: Node.js / JavaScript | `npmjs.org`, `npmjs.com`, `registry.npmjs.com`, `registry.npmjs.org`, `skimdb.npmjs.com`, `npm.pkg.github.com`, `api.npms.io`, `nodejs.org`, `yarnpkg.com`, `registry.yarnpkg.com`, `repo.yarnpkg.com`, `deb.nodesource.com`, `get.pnpm.io`, `bun.sh`, `deno.land`, `registry.bower.io`, `binaries.prisma.sh`, `aspire.dev` |
| Programming Languages & Package Managers: Perl | `cpan.org`, `www.cpan.org`, `metacpan.org`, `cpan.metacpan.org` |
| Programming Languages & Package Managers: PHP | `repo.packagist.org`, `packagist.org`, `getcomposer.org` |
| Programming Languages & Package Managers: Python | `pypi.python.org`, `pypi.org`, `pip.pypa.io`, `*.pythonhosted.org`, `files.pythonhosted.org`, `bootstrap.pypa.io`, `conda.binstar.org`, `conda.anaconda.org`, `binstar.org`, `anaconda.org`, `download.pytorch.org`, `repo.continuum.io`, `repo.anaconda.com` |
| Programming Languages & Package Managers: Ruby | `rubygems.org`, `api.rubygems.org`, `rubygems.pkg.github.com`, `bundler.rubygems.org`, `gems.rubyforge.org`, `gems.rubyonrails.org`, `index.rubygems.org`, `cache.ruby-lang.org`, `*.rvm.io` |
| Programming Languages & Package Managers: Rust | `crates.io`, `index.crates.io`, `static.crates.io`, `sh.rustup.rs`, `static.rust-lang.org` |
| Programming Languages & Package Managers: Swift | `download.swift.org`, `swift.org`, `cocoapods.org`, `cdn.cocoapods.org` |
| Infrastructure & Tools: HashiCorp | `releases.hashicorp.com`, `apt.releases.hashicorp.com`, `yum.releases.hashicorp.com`, `registry.terraform.io` |
| Infrastructure & Tools: JSON Schema | `json-schema.org`, `json.schemastore.org` |
| Infrastructure & Tools: Playwright | `playwright.download.prss.microsoft.com`, `cdn.playwright.dev`, `playwright.azureedge.net`, `playwright-akamai.azureedge.net`, `playwright-verizon.azureedge.net`, `storage.googleapis.com/chrome-for-testing-public` |
| Linux Package Managers: Debian | `deb.debian.org`, `security.debian.org`, `keyring.debian.org`, `packages.debian.org`, `debian.map.fastlydns.net`, `apt.llvm.org` |
| Other | `dl.k8s.io`, `pkgs.k8s.io` |
