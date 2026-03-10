'use strict';

const express = require('express');
const axios = require('axios');
const { v4: uuidv4 } = require('uuid');
const winston = require('winston');
const upload = require('../middleware/upload');

const router = express.Router();

const logger = winston.createLogger({
  level: process.env.LOG_LEVEL || 'info',
  format: winston.format.combine(winston.format.timestamp(), winston.format.json()),
  transports: [new winston.transports.Console()],
});

const PROCESSING_SERVICE_URL =
  process.env.PROCESSING_SERVICE_URL || 'http://processing-service:8000';

/**
 * POST /api/documents
 * Accepts a PDF or text file and forwards it to the processing service.
 */
const uploadMiddleware = (req, res, next) => {
  upload.single('document')(req, res, (err) => {
    if (err) {
      return res.status(400).json({ error: err.message });
    }
    next();
  });
};

router.post(
  '/',
  uploadMiddleware,
  async (req, res, next) => {
    if (!req.file) {
      return res.status(400).json({ error: 'No file uploaded. Attach a PDF or text file as "document".' });
    }

    const documentId = uuidv4();
    const meta = {
      id: documentId,
      originalName: req.file.originalname,
      mimeType: req.file.mimetype,
      sizeBytes: req.file.size,
      uploadedAt: new Date().toISOString(),
    };

    logger.info({ event: 'document_received', ...meta });

    try {
      const payload = {
        document_id: documentId,
        filename: req.file.originalname,
        mime_type: req.file.mimetype,
        content: req.file.buffer.toString('base64'),
      };

      const response = await axios.post(
        `${PROCESSING_SERVICE_URL}/process`,
        payload,
        { timeout: 10000, headers: { 'Content-Type': 'application/json' } }
      );

      logger.info({ event: 'document_forwarded', documentId, processingStatus: response.data.status });

      return res.status(202).json({
        message: 'Document accepted and queued for processing',
        documentId,
        processingResult: response.data,
      });
    } catch (err) {
      logger.error({ event: 'processing_forward_failed', documentId, error: err.message });
      return next(err);
    }
  }
);

/**
 * GET /api/documents/:id
 * Returns metadata for a previously submitted document (stub).
 */
router.get('/:id', (req, res) => {
  const { id } = req.params;
  // UUID validation
  const uuidRegex = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
  if (!uuidRegex.test(id)) {
    return res.status(400).json({ error: 'Invalid document ID format' });
  }
  // In production this would query MongoDB
  return res.status(200).json({ documentId: id, status: 'processing' });
});

module.exports = router;
