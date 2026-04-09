"""Document Data Extractor — Panel frontend."""

import asyncio
import io
import json
import os

import httpx
import panel as pn
import yaml

BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

DEFAULT_SCHEMA = {
    "company_name": "string",
    "bl_number": "string",
    "shipper": "string",
    "port_of_loading": "string",
    "port_of_discharge": "string",
    "place_of_acceptance": "string",
    "place_of_delivery": "string",
    "shipped_on_board_date": "string",
    "vessel_name": "string",
    "voyage_number": "string",
    "mark": "string",
    "container_numbers": "list",
    "lots": "string",
}

pn.extension("filedropper", sizing_mode="stretch_width")


class SchemaEditor(pn.viewable.Viewer):
    """Dynamic key/type schema editor."""

    def __init__(self, **params):
        super().__init__(**params)
        self._rows: list[dict] = []
        self._container = pn.Column()
        self._add_btn = pn.widgets.Button(
            name="+ Add field", button_type="light", width=130
        )
        self._add_btn.on_click(lambda e: self._add_row())
        for key, val_type in DEFAULT_SCHEMA.items():
            self._add_row(key, val_type)

    def _add_row(self, key: str = "", val_type: str = "string") -> None:
        key_input = pn.widgets.TextInput(
            value=key, placeholder="Field name", width=220
        )
        type_select = pn.widgets.Select(
            options=["string", "list"], value=val_type, width=110
        )
        remove_btn = pn.widgets.Button(name="✕", button_type="danger", width=40)
        row = pn.Row(key_input, type_select, remove_btn, align="center", margin=(2, 0))
        row_data = {"key": key_input, "type": type_select, "btn": remove_btn, "row": row}
        self._rows.append(row_data)

        def on_remove(event, rd=row_data):
            self._rows.remove(rd)
            self._refresh()

        remove_btn.on_click(on_remove)
        self._refresh()

    def _refresh(self) -> None:
        self._container.objects = [r["row"] for r in self._rows]

    def get_schema(self) -> dict:
        return {
            r["key"].value.strip(): r["type"].value
            for r in self._rows
            if r["key"].value.strip()
        }

    def __panel__(self):
        return pn.Column(self._container, self._add_btn)


class App(pn.viewable.Viewer):
    def __init__(self, **params):
        super().__init__(**params)

        # File upload
        self._file_dropper = pn.widgets.FileDropper(
            name="Drop a file here or click to browse",
            multiple=False,
            max_file_size="50MB",
            height=120,
        )

        # Schema editor inside a collapsible Card
        self._schema_editor = SchemaEditor()

        # Submit
        self._submit_btn = pn.widgets.Button(
            name="Extract Data", button_type="primary", width=160
        )
        self._submit_btn.on_click(self._on_submit)

        # Status / result
        self._status = pn.pane.Markdown("", sizing_mode="stretch_width")
        self._result = pn.pane.Markdown("", sizing_mode="stretch_width")

        # Download buttons (hidden until result is ready)
        self._dl_yaml = pn.widgets.FileDownload(
            label="Download YAML",
            filename="extracted_data.yaml",
            button_type="success",
            visible=False,
            width=160,
        )
        self._dl_json = pn.widgets.FileDownload(
            label="Download JSON",
            filename="extracted_data.json",
            button_type="default",
            visible=False,
            width=160,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_file(self) -> tuple[str, bytes] | tuple[None, None]:
        val = self._file_dropper.value
        if not val:
            return None, None
        if isinstance(val, dict):
            filename = next(iter(val))
            content = val[filename]
        else:
            filename = getattr(self._file_dropper, "filename", None) or "file"
            content = val
        if isinstance(content, str):
            import base64
            content = base64.b64decode(
                content.split(",", 1)[1] if "," in content else content
            )
        return filename, content

    def _set_status(self, msg: str) -> None:
        self._status.object = msg

    # ------------------------------------------------------------------
    # Main pipeline callback
    # ------------------------------------------------------------------

    async def _on_submit(self, event) -> None:
        filename, file_bytes = self._get_file()
        if file_bytes is None:
            self._set_status("⚠️ Please upload a file first.")
            return

        schema = self._schema_editor.get_schema()
        if not schema:
            self._set_status("⚠️ Schema cannot be empty.")
            return

        self._submit_btn.disabled = True
        self._dl_yaml.visible = False
        self._dl_json.visible = False
        self._result.object = ""

        try:
            async with httpx.AsyncClient(
                base_url=BACKEND_URL, timeout=300.0
            ) as client:
                # Steps 1 & 2 in parallel
                self._set_status("⏳ **Step 1/4** — Uploading file and storing schema…")
                file_task = asyncio.create_task(
                    client.post(
                        "/api/files",
                        files={"file": (filename, file_bytes)},
                    )
                )
                schema_task = asyncio.create_task(
                    client.post(
                        "/api/schemas",
                        json={"schema": schema},
                    )
                )
                file_resp, schema_resp = await asyncio.gather(file_task, schema_task)
                file_resp.raise_for_status()
                schema_resp.raise_for_status()

                file_id = file_resp.json()["file_id"]
                schema_id = schema_resp.json()["schema_id"]

                # Step 3 – extract content
                self._set_status("⏳ **Step 2/4** — Extracting text from file…")
                content_resp = await client.post(f"/api/files/{file_id}/content")
                content_resp.raise_for_status()
                file_content_id = content_resp.json()["file_content_id"]
                extraction_type = content_resp.json()["extraction_type"]
                extraction_note = (
                    " *(vision model used)*"
                    if extraction_type == "model"
                    else ""
                )

                # Step 4 – extract structured data
                self._set_status(
                    f"⏳ **Step 3/4** — Extracting structured data{extraction_note}…"
                )
                data_resp = await client.post(
                    "/api/structured-data",
                    json={
                        "file_content_id": file_content_id,
                        "schema_id": schema_id,
                    },
                )
                data_resp.raise_for_status()
                result_data: dict = data_resp.json()["structured_data"]

            # Display result
            self._set_status("✅ **Extraction complete!**")
            yaml_str = yaml.dump(
                result_data, allow_unicode=True, default_flow_style=False
            )
            self._result.object = f"## Extracted Data\n\n```yaml\n{yaml_str}\n```"

            # Wire up download callbacks
            def _make_yaml_cb(data: dict):
                def cb():
                    return io.BytesIO(
                        yaml.dump(
                            data, allow_unicode=True, default_flow_style=False
                        ).encode("utf-8")
                    )
                return cb

            def _make_json_cb(data: dict):
                def cb():
                    return io.BytesIO(
                        json.dumps(data, indent=2, ensure_ascii=False).encode("utf-8")
                    )
                return cb

            self._dl_yaml.callback = _make_yaml_cb(result_data)
            self._dl_json.callback = _make_json_cb(result_data)
            self._dl_yaml.visible = True
            self._dl_json.visible = True

        except httpx.HTTPStatusError as exc:
            self._set_status(
                f"❌ **Error {exc.response.status_code}:** {exc.response.text}"
            )
        except Exception as exc:
            self._set_status(f"❌ **Error:** {exc}")
        finally:
            self._submit_btn.disabled = False

    # ------------------------------------------------------------------
    # Layout
    # ------------------------------------------------------------------

    def __panel__(self):
        return pn.Column(
            pn.pane.Markdown("# Document Data Extractor"),
            pn.pane.Markdown(
                "Upload a document and extract structured data from it using AI."
            ),
            pn.layout.Divider(),
            pn.pane.Markdown("## 1 — Upload File"),
            self._file_dropper,
            pn.layout.Divider(),
            pn.Card(
                self._schema_editor,
                title="2 — Extraction Schema",
                collapsed=False,
                sizing_mode="stretch_width",
            ),
            pn.layout.Divider(),
            self._submit_btn,
            pn.layout.Divider(),
            self._status,
            self._result,
            pn.Row(self._dl_yaml, self._dl_json),
            max_width=920,
            margin=(24, 24),
        )


App().servable(title="Document Data Extractor")
