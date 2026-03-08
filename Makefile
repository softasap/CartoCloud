test:
	python -m pytest tests/ -v --tb=short

.PHONY: render-diagrams
render-diagrams:
	@echo "Rendering PlantUML diagrams to SVG and PNG..."
	@find inventory_documentation -name "*.puml" -exec sh -c 'puml_file="$$1"; echo "Rendering $$puml_file..."; plantuml -tsvg "$$${puml_file}"; plantuml -tpng "$$${puml_file}"' _ {} \;
	@echo "Diagram rendering complete."
