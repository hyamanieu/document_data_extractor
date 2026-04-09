## Overall objective

You have to build an application that can be easily extended to support new features with a microservice architecture.
This application is meant to upload file of various types, focussing on PDF, and extract structured data. Input and output examples are given in the folder ./examples.
The application must be able to be extended to support new file types and new structured data extraction.

## Architecture

The architecture must be done as follows:
- each service must be containerized using docker with light python images
- the application architecture must be layed out in a compose.yaml file specifying the services, the necessary networks, and the volume holding the postgresql data.
- there are 3 services:
  - a front-end using panel. A single folder corresponds to this service. The container must mount the code base of the folder.
  - a back-end using FastAPI, litellm, sqlalchemy, and alembic. A single folder corresponds to this service. The container must mount the code base of the folder.
  - a PostgreSQL database to log and store the given files and schema and outputted structured data. The container must mount the volume to store the data in a docker volume.
- a README.md contains information on how to run the application.
- a `.env.template` shows the environmental variables that must be given to run the application, including the API keys necessary to execute litellm. It will be copied and filed out into the `.env` file. 

### Back-end

- declare SQLAlchemy models for the PostgreSQL database as follows:
  - `File` model with the following fields:
    - `id` (UUID7, primary key)
    - `name` (string, index): the file name first time it was uploaded
    - `data` (blob): the binary content of the file
    - `hash` (string, index): a unique hash of the data to avoid duplication if the same file is reuploaded
    - `metadata` (JSON): the metadata of the file as JSON
    - `created_at` (datetime, index): default to NOW
  - `TargetSchema` model with the following fields:
    - `id` (UUID7, primary key)
    - `schema` (JSON, unique index): the schema of the target data as JSON
    - `created_at` (datetime, index): default to NOW
  - `FileContent` model with the following fields:
    - `id` (UUID7, primary)
    - `file_id` (UUID7, unique index): foreign key to `File.id` (1-1 relationship)
    - `content` (text): the content of the file as text
    - `extraction_type` (ENUM('text','model')): whether the content is raw text from the file or infered by a vision or data model.
    - `extraction_model` (string, nullable): the name of the model used to extract the content from images. Null if raw text.
    - `created_at` (datetime, index): default to NOW
  - `StructuredData` model with the following fields
    - `id` (UUID7, primary key)
    - `file_content_id` (UUID7): foreign key to `FileContent.id` (n-1 relationship: a single file may have several structured data if different schema were given)
    - `target_schema_id`(UUID7): foreign key to `TargetSchema.id` (n-1 relationship)
    - `structured_data` (JSON): the result in the given schema
    - `extraction_model` (string): the name of the model used to extract the structured data
    - `created_at` (datetime, index): default to NOW
    - add unicity of (`file_content_id`, `target_schema_id`)
- communicates with the Front-end using Fast-API
- Each endpoint must correspond to a step in the main pipeline (where compatible). The entrypoint is the post with the file and the schema.
- in the main pipeline, there are two critical steps using external AI services. the `litellm` python SDK library can be used to allow for multiple providers, defaulting to anthropic model:
  - a vision /file model to extract text from file, by passing `{"type": "file","file": {"file_data": base64_url,}},` to litellm `completition` function, where `base64_url` is the file content in base64, e.g. `base64_url = f"data:application/pdf;base64,{encoded_file}"` for PDF file.
  - an LLM to extract structured data from the text using `"response_format" : {" "type": "json_object" }`
- This is the pipeline for processing the file:
  1. the file is posted. It is hashed. If hash already exists in `File` table, returns `File.id`. If not, stores the file and returns the new `File.id`.
  2. The schema is posted. If schema already exists in the `TargetSchema` table, returns `TargetSchema.id`. If not, stores the schema and returns the new `TargetSchema.id`.
  3. If `file_id` (`File.id`) already existed in `FileContent`, return the `FileContent.id`. If not, the PDF file is processed to extract raw text then the new id is returned:
    a. If raw text is sufficient, save it in the `FileContent` table. Do not use a vision model if the amount of text is above a certain threshold, use a standard library to extract text from PDF or given file format (txt, csv, excel, word, open document format).
    b. If not, extract content from the file using litellm with the vision/file model. Save the content in the `FileContent` table. It must use a vision model. If the PDF contains several images, send them all in a single "content" list.
  4. verifies that the pair (`FileContent.id`, `TargetSchema.id`) does not exist in `StructuredData`. If it does, return the `StructuredData.structured_data`. If not, proceed to extract the structured data using the LLM and save it into the `StructuredData` table, and return `StructuredData.structured_data`.


### Front-end

A simple landing page with:
- a FileDropper to upload the given file
- An expandable set of widgets to adapt the given schema where the user may add keys and select as values either "string" or "list" with the default being:
```JSON
{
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
  "lots": "string"
}
```
- An area to display:
    - either the progress status as the front-end and the back end exchange data on each step of the pipeline.
    - or the outputted structured data in a Markdown once finished. Below there are two buttons: "download as YAML" or "dowload as JSON"

Note that steps 1 and 2 can be done in parallel by using appropriate async methods.

