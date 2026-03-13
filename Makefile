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

.PHONY: render-pdf
render-pdf:
	@echo "Rendering Markdown files to PDF..."
	@find inventory_documentation -name "*.md" -exec sh -c 'md_file="$$1"; echo "Rendering $$md_file..."; md2pdf "$${md_file}"' _ {} \;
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
