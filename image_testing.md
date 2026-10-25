## TEST AGENT PROMPT – IMAGE INTEGRATION RULES ##
- Always use base64-encoded images for all tests and requests.
- Accepted formats: JPEG, PNG, WEBP only (HEIC is transcoded server-side to JPEG before it reaches the model).
- Do not upload blank, solid-color, or uniform-variance images. Every image must contain real visual features (text, edges, textures).
- If the image is not PNG/JPEG/WEBP, transcode it to PNG or JPEG before upload; re-detect MIME after transforms.
- If animated, extract the first frame only. Resize large images to reasonable bounds.
