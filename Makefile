 test:
	python -m pytest tests/ -v --tb=short

.PHONY: render-diagrams
render-diagrams: render-plantuml render-mermaid
	@echo "All diagram rendering complete."

.PHONY: render-plantuml
render-plantuml:
	@echo "Rendering PlantUML diagrams to SVG and PNG..."
	@find inventory_documentation -name "*.puml" -exec sh -c 'puml_file="$$1"; echo "Rendering $$puml_file..."; plantuml -tsvg "$${puml_file}"; plantuml -tpng "$${puml_file}"' _ {} \;
	@echo "PlantUML rendering complete."

.PHONY: render-mermaid
render-mermaid:
	@echo "Rendering Mermaid diagrams to SVG..."
	@find inventory_documentation -name "*.mmd" -exec sh -c 'mmd_file="$$1"; echo "Rendering $$mmd_file..."; mmdc -i "$${mmd_file}" -o "$${mmd_file%.mmd}.svg"' _ {} \;
	@echo "Mermaid rendering complete."

.PHONY: validate-diagrams
validate-diagrams:
	@echo "Validating generated diagrams via render (exit code = validity)..."
	@find inventory_documentation -name "*.puml" -exec sh -c 'puml_file="$$1"; plantuml -tsvg "$${puml_file}" >/dev/null 2>&1 && echo "OK   $${puml_file}" || echo "FAIL $${puml_file}"' _ {} \;
	@find inventory_documentation -name "*.mmd" -exec sh -c 'mmd_file="$$1"; mmdc -i "$${mmd_file}" -o "/tmp/$$(basename "$${mmd_file%.mmd}").svg" >/dev/null 2>&1 && echo "OK   $${mmd_file}" || echo "FAIL $${mmd_file}"' _ {} \;
	@echo "Diagram validation complete."

FOLDER ?=
.PHONY: render-pdf
render-pdf:
	@echo "Rendering Markdown files to PDF..."
ifeq ($(FOLDER),)
	@find inventory_documentation -name "*.md" | while read -r md_file; do \
		echo "Rendering $$md_file..."; \
		md2pdf "$$md_file"; \
	done
else
	@find "inventory_documentation/$(FOLDER)" -name "*.md" | while read -r md_file; do \
		echo "Rendering $$md_file..."; \
		md2pdf "$$md_file"; \
	done
endif
	@echo "PDF rendering complete."
install-pdfunite: #pdf merger
	sudo apt-get install poppler-utils

install-cypher-shell:
	curl -L -o /tmp/cypher-shell.deb https://dist.neo4j.org/cypher-shell/cypher-shell_5.26.20_all.deb
	sudo dpkg -i /tmp/cypher-shell.deb || sudo apt-get -f install -y
	rm -f /tmp/cypher-shell.deb
	echo "The /usr/]bin/cypher-shell bash script should call org.neo4j.shell.Main instead of org.neo4j.shell.startup.CypherShellBoot."
	echo "These classes are in cypher-shell-5.26.20.jar. The directory containing the jar should be in the CLASSPATH variable in [/usr/]bin/cypher-shell."

install-md-generation:
	sudo apt install pandoc
	pipx-install pandoc-mermaid-filter
	pipx-install  pandoc-plantuml-filter
	npm install -g @mermaid-js/mermaid-cli
	sudo apt install texlive-xetex

.PHONY: generate_docs
generate_docs:
	@echo "Select an account:"
	@local_account=$$(jq -r '.accounts[].name' config.json | fzf); \
	if [ -n "$$local_account" ]; then \
		echo "Generating docs for account: $$local_account"; \
		python generate_inventory_docs.py --account "$$local_account"; \
	else \
		echo "No account selected"; \
	fi

.PHONY: generate_highlevel
generate_highlevel:
	@echo "Select an account:"
	@local_account=$$(jq -r '.accounts[].name' config.json | fzf); \
	if [ -z "$$local_account" ]; then echo "No account selected"; exit 1; fi; \
	echo "Select an environment (Esc to render ALL configured environments for this account):"; \
	local_env=$$(jq -r --arg a "$$local_account" '.accounts[] | select(.name==$$a) | .environments[]?.name' config.json | fzf); \
	if [ -n "$$local_env" ]; then \
		local_project=$$(jq -r --arg a "$$local_account" --arg e "$$local_env" '.accounts[] | select(.name==$$a) | .environments[] | select(.name==$$e) | .project' config.json); \
		echo "Generating highlevel_4p1 for $$local_env / $$local_project (account: $$local_account)"; \
		python src/generate_docs.py --account "$$local_account" --type highlevel_4p1 --environment "$$local_env" --project "$$local_project"; \
	else \
		echo "Generating highlevel_4p1 for all configured environments (account: $$local_account)"; \
		python src/generate_docs.py --account "$$local_account" --type highlevel_4p1; \
	fi

.PHONY: generate_summary_pdf
generate_summary_pdf:
	@echo "Select an account:"
	@local_account=$$(jq -r '.accounts[].name' config.json | fzf); \
	if [ -n "$$local_account" ]; then \
		echo "Generating PDFs for account: $$local_account"; \
		python generate_inventory_pdf.py --account "$$local_account"; \
	else \
		echo "No account selected"; \
	fi

.PHONY: generate_pdf_pages
generate_pdf_pages:
	@echo "Select an account:"
	@local_account=$$(jq -r '.accounts[].name' config.json | fzf); \
	if [ -n "$$local_account" ]; then \
		echo "Generating PDF pages for account: $$local_account"; \
		find "inventory_documentation/$$local_account" -name "*.md" | while read -r md_file; do \
			echo "Rendering $$md_file..."; \
			md2pdf "$$md_file"; \
		done; \
		echo "PDF rendering complete for account: $$local_account"; \
	else \
		echo "No account selected"; \
	fi
