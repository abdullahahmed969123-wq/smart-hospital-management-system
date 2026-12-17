/* eslint-disable @typescript-eslint/no-unused-vars */
/* eslint-disable no-unused-vars */
import { ZodError } from 'zod';
import { ErrorRequestHandler } from 'express';
import config from '../config';
import zodErrorSanitize from '../errors/zodErrorSanitize';
import handleCustomError from '../errors/handleCustomError';
import CustomError from '../errors/customError';
import httpStatus from 'http-status';

const globalErrorHandler: ErrorRequestHandler = (err, _req, res, _next) => {
  const errorResponse = {
    success: false,
    statusCode: 500,
    message: 'Internal Server Error!',
    errors: {},
    stack: config.nodeEnv === 'dev' ? err.stack : null
  };

  // console.log(err);

  if (err instanceof ZodError) {
    const errors = zodErrorSanitize(err);

    errorResponse.statusCode = httpStatus.BAD_REQUEST;
    errorResponse.message = 'Validation Failed!';
    errorResponse.errors = errors;
  } else if (err instanceof CustomError) {
    const errors = handleCustomError(err);

    errorResponse.statusCode = err.statusCode;
    errorResponse.message = err.message;
    errorResponse.errors = errors;
  } else if (err?.code === 'ORA-00001') {
    errorResponse.statusCode = httpStatus.CONFLICT;
    errorResponse.message = 'Duplicate entity!';
    errorResponse.errors = {};
  }

  return res.status(errorResponse.statusCode).json(errorResponse);
};

export default globalErrorHandler;
