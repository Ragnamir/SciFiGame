/*eslint-disable block-scoped-var, id-length, no-control-regex, no-magic-numbers, no-prototype-builtins, no-redeclare, no-shadow, no-var, sort-vars*/
"use strict";

var $protobuf = require("protobufjs/minimal");

// Common aliases
var $Reader = $protobuf.Reader, $Writer = $protobuf.Writer, $util = $protobuf.util;

// Exported root namespace
var $root = $protobuf.roots["default"] || ($protobuf.roots["default"] = {});

$root.coopgame = (function() {

    /**
     * Namespace coopgame.
     * @exports coopgame
     * @namespace
     */
    var coopgame = {};

    /**
     * ErrorCode enum.
     * @name coopgame.ErrorCode
     * @enum {number}
     * @property {number} ERROR_NONE=0 ERROR_NONE value
     * @property {number} SESSION_FULL=1 SESSION_FULL value
     * @property {number} SESSION_CLOSED=2 SESSION_CLOSED value
     * @property {number} NAME_TAKEN=3 NAME_TAKEN value
     * @property {number} SESSION_NOT_FOUND=4 SESSION_NOT_FOUND value
     * @property {number} INVALID_TOKEN=5 INVALID_TOKEN value
     * @property {number} PROTOCOL_MISMATCH=6 PROTOCOL_MISMATCH value
     * @property {number} RATE_LIMITED=7 RATE_LIMITED value
     * @property {number} BAD_REQUEST=8 BAD_REQUEST value
     * @property {number} INTERNAL=9 INTERNAL value
     */
    coopgame.ErrorCode = (function() {
        var valuesById = {}, values = Object.create(valuesById);
        values[valuesById[0] = "ERROR_NONE"] = 0;
        values[valuesById[1] = "SESSION_FULL"] = 1;
        values[valuesById[2] = "SESSION_CLOSED"] = 2;
        values[valuesById[3] = "NAME_TAKEN"] = 3;
        values[valuesById[4] = "SESSION_NOT_FOUND"] = 4;
        values[valuesById[5] = "INVALID_TOKEN"] = 5;
        values[valuesById[6] = "PROTOCOL_MISMATCH"] = 6;
        values[valuesById[7] = "RATE_LIMITED"] = 7;
        values[valuesById[8] = "BAD_REQUEST"] = 8;
        values[valuesById[9] = "INTERNAL"] = 9;
        return values;
    })();

    coopgame.Error = (function() {

        /**
         * Properties of an Error.
         * @memberof coopgame
         * @interface IError
         * @property {coopgame.ErrorCode|null} [code] Error code
         * @property {string|null} [message] Error message
         */

        /**
         * Constructs a new Error.
         * @memberof coopgame
         * @classdesc Represents an Error.
         * @implements IError
         * @constructor
         * @param {coopgame.IError=} [properties] Properties to set
         */
        function Error(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * Error code.
         * @member {coopgame.ErrorCode} code
         * @memberof coopgame.Error
         * @instance
         */
        Error.prototype.code = 0;

        /**
         * Error message.
         * @member {string} message
         * @memberof coopgame.Error
         * @instance
         */
        Error.prototype.message = "";

        /**
         * Creates a new Error instance using the specified properties.
         * @function create
         * @memberof coopgame.Error
         * @static
         * @param {coopgame.IError=} [properties] Properties to set
         * @returns {coopgame.Error} Error instance
         */
        Error.create = function create(properties) {
            return new Error(properties);
        };

        /**
         * Encodes the specified Error message. Does not implicitly {@link coopgame.Error.verify|verify} messages.
         * @function encode
         * @memberof coopgame.Error
         * @static
         * @param {coopgame.IError} message Error message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        Error.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.code != null && Object.hasOwnProperty.call(message, "code"))
                writer.uint32(/* id 1, wireType 0 =*/8).int32(message.code);
            if (message.message != null && Object.hasOwnProperty.call(message, "message"))
                writer.uint32(/* id 2, wireType 2 =*/18).string(message.message);
            return writer;
        };

        /**
         * Encodes the specified Error message, length delimited. Does not implicitly {@link coopgame.Error.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.Error
         * @static
         * @param {coopgame.IError} message Error message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        Error.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes an Error message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.Error
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.Error} Error
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        Error.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.Error();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.code = reader.int32();
                        break;
                    }
                case 2: {
                        message.message = reader.string();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes an Error message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.Error
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.Error} Error
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        Error.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies an Error message.
         * @function verify
         * @memberof coopgame.Error
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        Error.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.code != null && Object.hasOwnProperty.call(message, "code"))
                switch (message.code) {
                default:
                    return "code: enum value expected";
                case 0:
                case 1:
                case 2:
                case 3:
                case 4:
                case 5:
                case 6:
                case 7:
                case 8:
                case 9:
                    break;
                }
            if (message.message != null && Object.hasOwnProperty.call(message, "message"))
                if (!$util.isString(message.message))
                    return "message: string expected";
            return null;
        };

        /**
         * Creates an Error message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.Error
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.Error} Error
         */
        Error.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.Error)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.Error: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.Error();
            switch (object.code) {
            default:
                if (typeof object.code === "number") {
                    message.code = object.code;
                    break;
                }
                break;
            case "ERROR_NONE":
            case 0:
                message.code = 0;
                break;
            case "SESSION_FULL":
            case 1:
                message.code = 1;
                break;
            case "SESSION_CLOSED":
            case 2:
                message.code = 2;
                break;
            case "NAME_TAKEN":
            case 3:
                message.code = 3;
                break;
            case "SESSION_NOT_FOUND":
            case 4:
                message.code = 4;
                break;
            case "INVALID_TOKEN":
            case 5:
                message.code = 5;
                break;
            case "PROTOCOL_MISMATCH":
            case 6:
                message.code = 6;
                break;
            case "RATE_LIMITED":
            case 7:
                message.code = 7;
                break;
            case "BAD_REQUEST":
            case 8:
                message.code = 8;
                break;
            case "INTERNAL":
            case 9:
                message.code = 9;
                break;
            }
            if (object.message != null)
                message.message = String(object.message);
            return message;
        };

        /**
         * Creates a plain object from an Error message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.Error
         * @static
         * @param {coopgame.Error} message Error
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        Error.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.code = options.enums === String ? "ERROR_NONE" : 0;
                object.message = "";
            }
            if (message.code != null && Object.hasOwnProperty.call(message, "code"))
                object.code = options.enums === String ? $root.coopgame.ErrorCode[message.code] === undefined ? message.code : $root.coopgame.ErrorCode[message.code] : message.code;
            if (message.message != null && Object.hasOwnProperty.call(message, "message"))
                object.message = message.message;
            return object;
        };

        /**
         * Converts this Error to JSON.
         * @function toJSON
         * @memberof coopgame.Error
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        Error.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for Error
         * @function getTypeUrl
         * @memberof coopgame.Error
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        Error.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.Error";
        };

        return Error;
    })();

    coopgame.CreateSessionRequest = (function() {

        /**
         * Properties of a CreateSessionRequest.
         * @memberof coopgame
         * @interface ICreateSessionRequest
         * @property {string|null} [sessionId] CreateSessionRequest sessionId
         * @property {number|null} [seed] CreateSessionRequest seed
         */

        /**
         * Constructs a new CreateSessionRequest.
         * @memberof coopgame
         * @classdesc Represents a CreateSessionRequest.
         * @implements ICreateSessionRequest
         * @constructor
         * @param {coopgame.ICreateSessionRequest=} [properties] Properties to set
         */
        function CreateSessionRequest(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * CreateSessionRequest sessionId.
         * @member {string} sessionId
         * @memberof coopgame.CreateSessionRequest
         * @instance
         */
        CreateSessionRequest.prototype.sessionId = "";

        /**
         * CreateSessionRequest seed.
         * @member {number} seed
         * @memberof coopgame.CreateSessionRequest
         * @instance
         */
        CreateSessionRequest.prototype.seed = 0;

        /**
         * Creates a new CreateSessionRequest instance using the specified properties.
         * @function create
         * @memberof coopgame.CreateSessionRequest
         * @static
         * @param {coopgame.ICreateSessionRequest=} [properties] Properties to set
         * @returns {coopgame.CreateSessionRequest} CreateSessionRequest instance
         */
        CreateSessionRequest.create = function create(properties) {
            return new CreateSessionRequest(properties);
        };

        /**
         * Encodes the specified CreateSessionRequest message. Does not implicitly {@link coopgame.CreateSessionRequest.verify|verify} messages.
         * @function encode
         * @memberof coopgame.CreateSessionRequest
         * @static
         * @param {coopgame.ICreateSessionRequest} message CreateSessionRequest message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        CreateSessionRequest.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.sessionId != null && Object.hasOwnProperty.call(message, "sessionId"))
                writer.uint32(/* id 1, wireType 2 =*/10).string(message.sessionId);
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                writer.uint32(/* id 2, wireType 0 =*/16).uint32(message.seed);
            return writer;
        };

        /**
         * Encodes the specified CreateSessionRequest message, length delimited. Does not implicitly {@link coopgame.CreateSessionRequest.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.CreateSessionRequest
         * @static
         * @param {coopgame.ICreateSessionRequest} message CreateSessionRequest message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        CreateSessionRequest.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a CreateSessionRequest message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.CreateSessionRequest
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.CreateSessionRequest} CreateSessionRequest
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        CreateSessionRequest.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.CreateSessionRequest();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.sessionId = reader.string();
                        break;
                    }
                case 2: {
                        message.seed = reader.uint32();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a CreateSessionRequest message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.CreateSessionRequest
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.CreateSessionRequest} CreateSessionRequest
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        CreateSessionRequest.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a CreateSessionRequest message.
         * @function verify
         * @memberof coopgame.CreateSessionRequest
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        CreateSessionRequest.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.sessionId != null && Object.hasOwnProperty.call(message, "sessionId"))
                if (!$util.isString(message.sessionId))
                    return "sessionId: string expected";
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                if (!$util.isInteger(message.seed))
                    return "seed: integer expected";
            return null;
        };

        /**
         * Creates a CreateSessionRequest message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.CreateSessionRequest
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.CreateSessionRequest} CreateSessionRequest
         */
        CreateSessionRequest.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.CreateSessionRequest)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.CreateSessionRequest: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.CreateSessionRequest();
            if (object.sessionId != null)
                message.sessionId = String(object.sessionId);
            if (object.seed != null)
                message.seed = object.seed >>> 0;
            return message;
        };

        /**
         * Creates a plain object from a CreateSessionRequest message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.CreateSessionRequest
         * @static
         * @param {coopgame.CreateSessionRequest} message CreateSessionRequest
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        CreateSessionRequest.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.sessionId = "";
                object.seed = 0;
            }
            if (message.sessionId != null && Object.hasOwnProperty.call(message, "sessionId"))
                object.sessionId = message.sessionId;
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                object.seed = message.seed;
            return object;
        };

        /**
         * Converts this CreateSessionRequest to JSON.
         * @function toJSON
         * @memberof coopgame.CreateSessionRequest
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        CreateSessionRequest.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for CreateSessionRequest
         * @function getTypeUrl
         * @memberof coopgame.CreateSessionRequest
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        CreateSessionRequest.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.CreateSessionRequest";
        };

        return CreateSessionRequest;
    })();

    coopgame.CreateSessionResponse = (function() {

        /**
         * Properties of a CreateSessionResponse.
         * @memberof coopgame
         * @interface ICreateSessionResponse
         * @property {string|null} [sessionId] CreateSessionResponse sessionId
         * @property {number|null} [seed] CreateSessionResponse seed
         * @property {string|null} [wsUrl] CreateSessionResponse wsUrl
         * @property {number|null} [protocolVersion] CreateSessionResponse protocolVersion
         * @property {number|null} [tickHz] CreateSessionResponse tickHz
         */

        /**
         * Constructs a new CreateSessionResponse.
         * @memberof coopgame
         * @classdesc Represents a CreateSessionResponse.
         * @implements ICreateSessionResponse
         * @constructor
         * @param {coopgame.ICreateSessionResponse=} [properties] Properties to set
         */
        function CreateSessionResponse(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * CreateSessionResponse sessionId.
         * @member {string} sessionId
         * @memberof coopgame.CreateSessionResponse
         * @instance
         */
        CreateSessionResponse.prototype.sessionId = "";

        /**
         * CreateSessionResponse seed.
         * @member {number} seed
         * @memberof coopgame.CreateSessionResponse
         * @instance
         */
        CreateSessionResponse.prototype.seed = 0;

        /**
         * CreateSessionResponse wsUrl.
         * @member {string} wsUrl
         * @memberof coopgame.CreateSessionResponse
         * @instance
         */
        CreateSessionResponse.prototype.wsUrl = "";

        /**
         * CreateSessionResponse protocolVersion.
         * @member {number} protocolVersion
         * @memberof coopgame.CreateSessionResponse
         * @instance
         */
        CreateSessionResponse.prototype.protocolVersion = 0;

        /**
         * CreateSessionResponse tickHz.
         * @member {number} tickHz
         * @memberof coopgame.CreateSessionResponse
         * @instance
         */
        CreateSessionResponse.prototype.tickHz = 0;

        /**
         * Creates a new CreateSessionResponse instance using the specified properties.
         * @function create
         * @memberof coopgame.CreateSessionResponse
         * @static
         * @param {coopgame.ICreateSessionResponse=} [properties] Properties to set
         * @returns {coopgame.CreateSessionResponse} CreateSessionResponse instance
         */
        CreateSessionResponse.create = function create(properties) {
            return new CreateSessionResponse(properties);
        };

        /**
         * Encodes the specified CreateSessionResponse message. Does not implicitly {@link coopgame.CreateSessionResponse.verify|verify} messages.
         * @function encode
         * @memberof coopgame.CreateSessionResponse
         * @static
         * @param {coopgame.ICreateSessionResponse} message CreateSessionResponse message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        CreateSessionResponse.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.sessionId != null && Object.hasOwnProperty.call(message, "sessionId"))
                writer.uint32(/* id 1, wireType 2 =*/10).string(message.sessionId);
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                writer.uint32(/* id 2, wireType 0 =*/16).uint32(message.seed);
            if (message.wsUrl != null && Object.hasOwnProperty.call(message, "wsUrl"))
                writer.uint32(/* id 3, wireType 2 =*/26).string(message.wsUrl);
            if (message.protocolVersion != null && Object.hasOwnProperty.call(message, "protocolVersion"))
                writer.uint32(/* id 4, wireType 0 =*/32).uint32(message.protocolVersion);
            if (message.tickHz != null && Object.hasOwnProperty.call(message, "tickHz"))
                writer.uint32(/* id 5, wireType 0 =*/40).uint32(message.tickHz);
            return writer;
        };

        /**
         * Encodes the specified CreateSessionResponse message, length delimited. Does not implicitly {@link coopgame.CreateSessionResponse.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.CreateSessionResponse
         * @static
         * @param {coopgame.ICreateSessionResponse} message CreateSessionResponse message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        CreateSessionResponse.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a CreateSessionResponse message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.CreateSessionResponse
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.CreateSessionResponse} CreateSessionResponse
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        CreateSessionResponse.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.CreateSessionResponse();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.sessionId = reader.string();
                        break;
                    }
                case 2: {
                        message.seed = reader.uint32();
                        break;
                    }
                case 3: {
                        message.wsUrl = reader.string();
                        break;
                    }
                case 4: {
                        message.protocolVersion = reader.uint32();
                        break;
                    }
                case 5: {
                        message.tickHz = reader.uint32();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a CreateSessionResponse message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.CreateSessionResponse
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.CreateSessionResponse} CreateSessionResponse
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        CreateSessionResponse.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a CreateSessionResponse message.
         * @function verify
         * @memberof coopgame.CreateSessionResponse
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        CreateSessionResponse.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.sessionId != null && Object.hasOwnProperty.call(message, "sessionId"))
                if (!$util.isString(message.sessionId))
                    return "sessionId: string expected";
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                if (!$util.isInteger(message.seed))
                    return "seed: integer expected";
            if (message.wsUrl != null && Object.hasOwnProperty.call(message, "wsUrl"))
                if (!$util.isString(message.wsUrl))
                    return "wsUrl: string expected";
            if (message.protocolVersion != null && Object.hasOwnProperty.call(message, "protocolVersion"))
                if (!$util.isInteger(message.protocolVersion))
                    return "protocolVersion: integer expected";
            if (message.tickHz != null && Object.hasOwnProperty.call(message, "tickHz"))
                if (!$util.isInteger(message.tickHz))
                    return "tickHz: integer expected";
            return null;
        };

        /**
         * Creates a CreateSessionResponse message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.CreateSessionResponse
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.CreateSessionResponse} CreateSessionResponse
         */
        CreateSessionResponse.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.CreateSessionResponse)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.CreateSessionResponse: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.CreateSessionResponse();
            if (object.sessionId != null)
                message.sessionId = String(object.sessionId);
            if (object.seed != null)
                message.seed = object.seed >>> 0;
            if (object.wsUrl != null)
                message.wsUrl = String(object.wsUrl);
            if (object.protocolVersion != null)
                message.protocolVersion = object.protocolVersion >>> 0;
            if (object.tickHz != null)
                message.tickHz = object.tickHz >>> 0;
            return message;
        };

        /**
         * Creates a plain object from a CreateSessionResponse message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.CreateSessionResponse
         * @static
         * @param {coopgame.CreateSessionResponse} message CreateSessionResponse
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        CreateSessionResponse.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.sessionId = "";
                object.seed = 0;
                object.wsUrl = "";
                object.protocolVersion = 0;
                object.tickHz = 0;
            }
            if (message.sessionId != null && Object.hasOwnProperty.call(message, "sessionId"))
                object.sessionId = message.sessionId;
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                object.seed = message.seed;
            if (message.wsUrl != null && Object.hasOwnProperty.call(message, "wsUrl"))
                object.wsUrl = message.wsUrl;
            if (message.protocolVersion != null && Object.hasOwnProperty.call(message, "protocolVersion"))
                object.protocolVersion = message.protocolVersion;
            if (message.tickHz != null && Object.hasOwnProperty.call(message, "tickHz"))
                object.tickHz = message.tickHz;
            return object;
        };

        /**
         * Converts this CreateSessionResponse to JSON.
         * @function toJSON
         * @memberof coopgame.CreateSessionResponse
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        CreateSessionResponse.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for CreateSessionResponse
         * @function getTypeUrl
         * @memberof coopgame.CreateSessionResponse
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        CreateSessionResponse.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.CreateSessionResponse";
        };

        return CreateSessionResponse;
    })();

    coopgame.JoinSessionRequest = (function() {

        /**
         * Properties of a JoinSessionRequest.
         * @memberof coopgame
         * @interface IJoinSessionRequest
         * @property {string|null} [name] JoinSessionRequest name
         */

        /**
         * Constructs a new JoinSessionRequest.
         * @memberof coopgame
         * @classdesc Represents a JoinSessionRequest.
         * @implements IJoinSessionRequest
         * @constructor
         * @param {coopgame.IJoinSessionRequest=} [properties] Properties to set
         */
        function JoinSessionRequest(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * JoinSessionRequest name.
         * @member {string} name
         * @memberof coopgame.JoinSessionRequest
         * @instance
         */
        JoinSessionRequest.prototype.name = "";

        /**
         * Creates a new JoinSessionRequest instance using the specified properties.
         * @function create
         * @memberof coopgame.JoinSessionRequest
         * @static
         * @param {coopgame.IJoinSessionRequest=} [properties] Properties to set
         * @returns {coopgame.JoinSessionRequest} JoinSessionRequest instance
         */
        JoinSessionRequest.create = function create(properties) {
            return new JoinSessionRequest(properties);
        };

        /**
         * Encodes the specified JoinSessionRequest message. Does not implicitly {@link coopgame.JoinSessionRequest.verify|verify} messages.
         * @function encode
         * @memberof coopgame.JoinSessionRequest
         * @static
         * @param {coopgame.IJoinSessionRequest} message JoinSessionRequest message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        JoinSessionRequest.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.name != null && Object.hasOwnProperty.call(message, "name"))
                writer.uint32(/* id 1, wireType 2 =*/10).string(message.name);
            return writer;
        };

        /**
         * Encodes the specified JoinSessionRequest message, length delimited. Does not implicitly {@link coopgame.JoinSessionRequest.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.JoinSessionRequest
         * @static
         * @param {coopgame.IJoinSessionRequest} message JoinSessionRequest message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        JoinSessionRequest.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a JoinSessionRequest message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.JoinSessionRequest
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.JoinSessionRequest} JoinSessionRequest
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        JoinSessionRequest.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.JoinSessionRequest();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.name = reader.string();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a JoinSessionRequest message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.JoinSessionRequest
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.JoinSessionRequest} JoinSessionRequest
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        JoinSessionRequest.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a JoinSessionRequest message.
         * @function verify
         * @memberof coopgame.JoinSessionRequest
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        JoinSessionRequest.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.name != null && Object.hasOwnProperty.call(message, "name"))
                if (!$util.isString(message.name))
                    return "name: string expected";
            return null;
        };

        /**
         * Creates a JoinSessionRequest message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.JoinSessionRequest
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.JoinSessionRequest} JoinSessionRequest
         */
        JoinSessionRequest.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.JoinSessionRequest)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.JoinSessionRequest: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.JoinSessionRequest();
            if (object.name != null)
                message.name = String(object.name);
            return message;
        };

        /**
         * Creates a plain object from a JoinSessionRequest message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.JoinSessionRequest
         * @static
         * @param {coopgame.JoinSessionRequest} message JoinSessionRequest
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        JoinSessionRequest.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults)
                object.name = "";
            if (message.name != null && Object.hasOwnProperty.call(message, "name"))
                object.name = message.name;
            return object;
        };

        /**
         * Converts this JoinSessionRequest to JSON.
         * @function toJSON
         * @memberof coopgame.JoinSessionRequest
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        JoinSessionRequest.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for JoinSessionRequest
         * @function getTypeUrl
         * @memberof coopgame.JoinSessionRequest
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        JoinSessionRequest.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.JoinSessionRequest";
        };

        return JoinSessionRequest;
    })();

    coopgame.JoinSessionResponse = (function() {

        /**
         * Properties of a JoinSessionResponse.
         * @memberof coopgame
         * @interface IJoinSessionResponse
         * @property {string|null} [sessionId] JoinSessionResponse sessionId
         * @property {number|null} [playerId] JoinSessionResponse playerId
         * @property {string|null} [token] JoinSessionResponse token
         * @property {string|null} [wsUrl] JoinSessionResponse wsUrl
         * @property {number|null} [seed] JoinSessionResponse seed
         * @property {number|null} [protocolVersion] JoinSessionResponse protocolVersion
         * @property {coopgame.ICharacterConfig|null} [config] JoinSessionResponse config
         * @property {number|Long|null} [joinTick] JoinSessionResponse joinTick
         */

        /**
         * Constructs a new JoinSessionResponse.
         * @memberof coopgame
         * @classdesc Represents a JoinSessionResponse.
         * @implements IJoinSessionResponse
         * @constructor
         * @param {coopgame.IJoinSessionResponse=} [properties] Properties to set
         */
        function JoinSessionResponse(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * JoinSessionResponse sessionId.
         * @member {string} sessionId
         * @memberof coopgame.JoinSessionResponse
         * @instance
         */
        JoinSessionResponse.prototype.sessionId = "";

        /**
         * JoinSessionResponse playerId.
         * @member {number} playerId
         * @memberof coopgame.JoinSessionResponse
         * @instance
         */
        JoinSessionResponse.prototype.playerId = 0;

        /**
         * JoinSessionResponse token.
         * @member {string} token
         * @memberof coopgame.JoinSessionResponse
         * @instance
         */
        JoinSessionResponse.prototype.token = "";

        /**
         * JoinSessionResponse wsUrl.
         * @member {string} wsUrl
         * @memberof coopgame.JoinSessionResponse
         * @instance
         */
        JoinSessionResponse.prototype.wsUrl = "";

        /**
         * JoinSessionResponse seed.
         * @member {number} seed
         * @memberof coopgame.JoinSessionResponse
         * @instance
         */
        JoinSessionResponse.prototype.seed = 0;

        /**
         * JoinSessionResponse protocolVersion.
         * @member {number} protocolVersion
         * @memberof coopgame.JoinSessionResponse
         * @instance
         */
        JoinSessionResponse.prototype.protocolVersion = 0;

        /**
         * JoinSessionResponse config.
         * @member {coopgame.ICharacterConfig|null|undefined} config
         * @memberof coopgame.JoinSessionResponse
         * @instance
         */
        JoinSessionResponse.prototype.config = null;

        /**
         * JoinSessionResponse joinTick.
         * @member {number|Long} joinTick
         * @memberof coopgame.JoinSessionResponse
         * @instance
         */
        JoinSessionResponse.prototype.joinTick = $util.Long ? $util.Long.fromBits(0,0,true) : 0;

        /**
         * Creates a new JoinSessionResponse instance using the specified properties.
         * @function create
         * @memberof coopgame.JoinSessionResponse
         * @static
         * @param {coopgame.IJoinSessionResponse=} [properties] Properties to set
         * @returns {coopgame.JoinSessionResponse} JoinSessionResponse instance
         */
        JoinSessionResponse.create = function create(properties) {
            return new JoinSessionResponse(properties);
        };

        /**
         * Encodes the specified JoinSessionResponse message. Does not implicitly {@link coopgame.JoinSessionResponse.verify|verify} messages.
         * @function encode
         * @memberof coopgame.JoinSessionResponse
         * @static
         * @param {coopgame.IJoinSessionResponse} message JoinSessionResponse message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        JoinSessionResponse.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.sessionId != null && Object.hasOwnProperty.call(message, "sessionId"))
                writer.uint32(/* id 1, wireType 2 =*/10).string(message.sessionId);
            if (message.playerId != null && Object.hasOwnProperty.call(message, "playerId"))
                writer.uint32(/* id 2, wireType 0 =*/16).uint32(message.playerId);
            if (message.token != null && Object.hasOwnProperty.call(message, "token"))
                writer.uint32(/* id 3, wireType 2 =*/26).string(message.token);
            if (message.wsUrl != null && Object.hasOwnProperty.call(message, "wsUrl"))
                writer.uint32(/* id 4, wireType 2 =*/34).string(message.wsUrl);
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                writer.uint32(/* id 5, wireType 0 =*/40).uint32(message.seed);
            if (message.protocolVersion != null && Object.hasOwnProperty.call(message, "protocolVersion"))
                writer.uint32(/* id 6, wireType 0 =*/48).uint32(message.protocolVersion);
            if (message.config != null && Object.hasOwnProperty.call(message, "config"))
                $root.coopgame.CharacterConfig.encode(message.config, writer.uint32(/* id 7, wireType 2 =*/58).fork(), q + 1).ldelim();
            if (message.joinTick != null && Object.hasOwnProperty.call(message, "joinTick"))
                writer.uint32(/* id 8, wireType 0 =*/64).uint64(message.joinTick);
            return writer;
        };

        /**
         * Encodes the specified JoinSessionResponse message, length delimited. Does not implicitly {@link coopgame.JoinSessionResponse.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.JoinSessionResponse
         * @static
         * @param {coopgame.IJoinSessionResponse} message JoinSessionResponse message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        JoinSessionResponse.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a JoinSessionResponse message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.JoinSessionResponse
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.JoinSessionResponse} JoinSessionResponse
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        JoinSessionResponse.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.JoinSessionResponse();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.sessionId = reader.string();
                        break;
                    }
                case 2: {
                        message.playerId = reader.uint32();
                        break;
                    }
                case 3: {
                        message.token = reader.string();
                        break;
                    }
                case 4: {
                        message.wsUrl = reader.string();
                        break;
                    }
                case 5: {
                        message.seed = reader.uint32();
                        break;
                    }
                case 6: {
                        message.protocolVersion = reader.uint32();
                        break;
                    }
                case 7: {
                        message.config = $root.coopgame.CharacterConfig.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 8: {
                        message.joinTick = reader.uint64();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a JoinSessionResponse message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.JoinSessionResponse
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.JoinSessionResponse} JoinSessionResponse
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        JoinSessionResponse.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a JoinSessionResponse message.
         * @function verify
         * @memberof coopgame.JoinSessionResponse
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        JoinSessionResponse.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.sessionId != null && Object.hasOwnProperty.call(message, "sessionId"))
                if (!$util.isString(message.sessionId))
                    return "sessionId: string expected";
            if (message.playerId != null && Object.hasOwnProperty.call(message, "playerId"))
                if (!$util.isInteger(message.playerId))
                    return "playerId: integer expected";
            if (message.token != null && Object.hasOwnProperty.call(message, "token"))
                if (!$util.isString(message.token))
                    return "token: string expected";
            if (message.wsUrl != null && Object.hasOwnProperty.call(message, "wsUrl"))
                if (!$util.isString(message.wsUrl))
                    return "wsUrl: string expected";
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                if (!$util.isInteger(message.seed))
                    return "seed: integer expected";
            if (message.protocolVersion != null && Object.hasOwnProperty.call(message, "protocolVersion"))
                if (!$util.isInteger(message.protocolVersion))
                    return "protocolVersion: integer expected";
            if (message.config != null && Object.hasOwnProperty.call(message, "config")) {
                var error = $root.coopgame.CharacterConfig.verify(message.config, long + 1);
                if (error)
                    return "config." + error;
            }
            if (message.joinTick != null && Object.hasOwnProperty.call(message, "joinTick"))
                if (!$util.isInteger(message.joinTick) && !(message.joinTick && $util.isInteger(message.joinTick.low) && $util.isInteger(message.joinTick.high)))
                    return "joinTick: integer|Long expected";
            return null;
        };

        /**
         * Creates a JoinSessionResponse message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.JoinSessionResponse
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.JoinSessionResponse} JoinSessionResponse
         */
        JoinSessionResponse.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.JoinSessionResponse)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.JoinSessionResponse: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.JoinSessionResponse();
            if (object.sessionId != null)
                message.sessionId = String(object.sessionId);
            if (object.playerId != null)
                message.playerId = object.playerId >>> 0;
            if (object.token != null)
                message.token = String(object.token);
            if (object.wsUrl != null)
                message.wsUrl = String(object.wsUrl);
            if (object.seed != null)
                message.seed = object.seed >>> 0;
            if (object.protocolVersion != null)
                message.protocolVersion = object.protocolVersion >>> 0;
            if (object.config != null) {
                if (!$util.isObject(object.config))
                    throw TypeError(".coopgame.JoinSessionResponse.config: object expected");
                message.config = $root.coopgame.CharacterConfig.fromObject(object.config, long + 1);
            }
            if (object.joinTick != null)
                if ($util.Long)
                    message.joinTick = $util.Long.fromValue(object.joinTick, true);
                else if (typeof object.joinTick === "string")
                    message.joinTick = parseInt(object.joinTick, 10);
                else if (typeof object.joinTick === "number")
                    message.joinTick = object.joinTick;
                else if (typeof object.joinTick === "object")
                    message.joinTick = new $util.LongBits(object.joinTick.low >>> 0, object.joinTick.high >>> 0).toNumber(true);
            return message;
        };

        /**
         * Creates a plain object from a JoinSessionResponse message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.JoinSessionResponse
         * @static
         * @param {coopgame.JoinSessionResponse} message JoinSessionResponse
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        JoinSessionResponse.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.sessionId = "";
                object.playerId = 0;
                object.token = "";
                object.wsUrl = "";
                object.seed = 0;
                object.protocolVersion = 0;
                object.config = null;
                if ($util.Long) {
                    var long = new $util.Long(0, 0, true);
                    object.joinTick = options.longs === String ? long.toString() : options.longs === Number ? long.toNumber() : typeof BigInt !== "undefined" && options.longs === BigInt ? long.toBigInt() : long;
                } else
                    object.joinTick = options.longs === String ? "0" : typeof BigInt !== "undefined" && options.longs === BigInt ? BigInt("0") : 0;
            }
            if (message.sessionId != null && Object.hasOwnProperty.call(message, "sessionId"))
                object.sessionId = message.sessionId;
            if (message.playerId != null && Object.hasOwnProperty.call(message, "playerId"))
                object.playerId = message.playerId;
            if (message.token != null && Object.hasOwnProperty.call(message, "token"))
                object.token = message.token;
            if (message.wsUrl != null && Object.hasOwnProperty.call(message, "wsUrl"))
                object.wsUrl = message.wsUrl;
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                object.seed = message.seed;
            if (message.protocolVersion != null && Object.hasOwnProperty.call(message, "protocolVersion"))
                object.protocolVersion = message.protocolVersion;
            if (message.config != null && Object.hasOwnProperty.call(message, "config"))
                object.config = $root.coopgame.CharacterConfig.toObject(message.config, options, q + 1);
            if (message.joinTick != null && Object.hasOwnProperty.call(message, "joinTick"))
                if (typeof BigInt !== "undefined" && options.longs === BigInt)
                    object.joinTick = typeof message.joinTick === "number" ? BigInt(message.joinTick) : $util.Long.fromBits(message.joinTick.low >>> 0, message.joinTick.high >>> 0, true).toBigInt();
                else if (typeof message.joinTick === "number")
                    object.joinTick = options.longs === String ? String(message.joinTick) : message.joinTick;
                else
                    object.joinTick = options.longs === String ? $util.Long.prototype.toString.call(message.joinTick) : options.longs === Number ? new $util.LongBits(message.joinTick.low >>> 0, message.joinTick.high >>> 0).toNumber(true) : message.joinTick;
            return object;
        };

        /**
         * Converts this JoinSessionResponse to JSON.
         * @function toJSON
         * @memberof coopgame.JoinSessionResponse
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        JoinSessionResponse.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for JoinSessionResponse
         * @function getTypeUrl
         * @memberof coopgame.JoinSessionResponse
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        JoinSessionResponse.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.JoinSessionResponse";
        };

        return JoinSessionResponse;
    })();

    coopgame.SessionStatus = (function() {

        /**
         * Properties of a SessionStatus.
         * @memberof coopgame
         * @interface ISessionStatus
         * @property {string|null} [sessionId] SessionStatus sessionId
         * @property {string|null} [state] SessionStatus state
         * @property {number|Long|null} [tick] SessionStatus tick
         * @property {number|null} [players] SessionStatus players
         * @property {number|null} [reserved] SessionStatus reserved
         * @property {number|null} [seed] SessionStatus seed
         * @property {number|null} [protocolVersion] SessionStatus protocolVersion
         * @property {number|null} [maxPlayers] SessionStatus maxPlayers
         * @property {number|null} [tickHz] SessionStatus tickHz
         * @property {number|Long|null} [p99TickNanos] SessionStatus p99TickNanos
         * @property {number|Long|null} [maxTickNanos] SessionStatus maxTickNanos
         */

        /**
         * Constructs a new SessionStatus.
         * @memberof coopgame
         * @classdesc Represents a SessionStatus.
         * @implements ISessionStatus
         * @constructor
         * @param {coopgame.ISessionStatus=} [properties] Properties to set
         */
        function SessionStatus(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * SessionStatus sessionId.
         * @member {string} sessionId
         * @memberof coopgame.SessionStatus
         * @instance
         */
        SessionStatus.prototype.sessionId = "";

        /**
         * SessionStatus state.
         * @member {string} state
         * @memberof coopgame.SessionStatus
         * @instance
         */
        SessionStatus.prototype.state = "";

        /**
         * SessionStatus tick.
         * @member {number|Long} tick
         * @memberof coopgame.SessionStatus
         * @instance
         */
        SessionStatus.prototype.tick = $util.Long ? $util.Long.fromBits(0,0,true) : 0;

        /**
         * SessionStatus players.
         * @member {number} players
         * @memberof coopgame.SessionStatus
         * @instance
         */
        SessionStatus.prototype.players = 0;

        /**
         * SessionStatus reserved.
         * @member {number} reserved
         * @memberof coopgame.SessionStatus
         * @instance
         */
        SessionStatus.prototype.reserved = 0;

        /**
         * SessionStatus seed.
         * @member {number} seed
         * @memberof coopgame.SessionStatus
         * @instance
         */
        SessionStatus.prototype.seed = 0;

        /**
         * SessionStatus protocolVersion.
         * @member {number} protocolVersion
         * @memberof coopgame.SessionStatus
         * @instance
         */
        SessionStatus.prototype.protocolVersion = 0;

        /**
         * SessionStatus maxPlayers.
         * @member {number} maxPlayers
         * @memberof coopgame.SessionStatus
         * @instance
         */
        SessionStatus.prototype.maxPlayers = 0;

        /**
         * SessionStatus tickHz.
         * @member {number} tickHz
         * @memberof coopgame.SessionStatus
         * @instance
         */
        SessionStatus.prototype.tickHz = 0;

        /**
         * SessionStatus p99TickNanos.
         * @member {number|Long} p99TickNanos
         * @memberof coopgame.SessionStatus
         * @instance
         */
        SessionStatus.prototype.p99TickNanos = $util.Long ? $util.Long.fromBits(0,0,true) : 0;

        /**
         * SessionStatus maxTickNanos.
         * @member {number|Long} maxTickNanos
         * @memberof coopgame.SessionStatus
         * @instance
         */
        SessionStatus.prototype.maxTickNanos = $util.Long ? $util.Long.fromBits(0,0,true) : 0;

        /**
         * Creates a new SessionStatus instance using the specified properties.
         * @function create
         * @memberof coopgame.SessionStatus
         * @static
         * @param {coopgame.ISessionStatus=} [properties] Properties to set
         * @returns {coopgame.SessionStatus} SessionStatus instance
         */
        SessionStatus.create = function create(properties) {
            return new SessionStatus(properties);
        };

        /**
         * Encodes the specified SessionStatus message. Does not implicitly {@link coopgame.SessionStatus.verify|verify} messages.
         * @function encode
         * @memberof coopgame.SessionStatus
         * @static
         * @param {coopgame.ISessionStatus} message SessionStatus message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        SessionStatus.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.sessionId != null && Object.hasOwnProperty.call(message, "sessionId"))
                writer.uint32(/* id 1, wireType 2 =*/10).string(message.sessionId);
            if (message.state != null && Object.hasOwnProperty.call(message, "state"))
                writer.uint32(/* id 2, wireType 2 =*/18).string(message.state);
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                writer.uint32(/* id 3, wireType 0 =*/24).uint64(message.tick);
            if (message.players != null && Object.hasOwnProperty.call(message, "players"))
                writer.uint32(/* id 4, wireType 0 =*/32).uint32(message.players);
            if (message.reserved != null && Object.hasOwnProperty.call(message, "reserved"))
                writer.uint32(/* id 5, wireType 0 =*/40).uint32(message.reserved);
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                writer.uint32(/* id 6, wireType 0 =*/48).uint32(message.seed);
            if (message.protocolVersion != null && Object.hasOwnProperty.call(message, "protocolVersion"))
                writer.uint32(/* id 7, wireType 0 =*/56).uint32(message.protocolVersion);
            if (message.maxPlayers != null && Object.hasOwnProperty.call(message, "maxPlayers"))
                writer.uint32(/* id 8, wireType 0 =*/64).uint32(message.maxPlayers);
            if (message.tickHz != null && Object.hasOwnProperty.call(message, "tickHz"))
                writer.uint32(/* id 9, wireType 0 =*/72).uint32(message.tickHz);
            if (message.p99TickNanos != null && Object.hasOwnProperty.call(message, "p99TickNanos"))
                writer.uint32(/* id 10, wireType 0 =*/80).uint64(message.p99TickNanos);
            if (message.maxTickNanos != null && Object.hasOwnProperty.call(message, "maxTickNanos"))
                writer.uint32(/* id 11, wireType 0 =*/88).uint64(message.maxTickNanos);
            return writer;
        };

        /**
         * Encodes the specified SessionStatus message, length delimited. Does not implicitly {@link coopgame.SessionStatus.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.SessionStatus
         * @static
         * @param {coopgame.ISessionStatus} message SessionStatus message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        SessionStatus.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a SessionStatus message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.SessionStatus
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.SessionStatus} SessionStatus
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        SessionStatus.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.SessionStatus();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.sessionId = reader.string();
                        break;
                    }
                case 2: {
                        message.state = reader.string();
                        break;
                    }
                case 3: {
                        message.tick = reader.uint64();
                        break;
                    }
                case 4: {
                        message.players = reader.uint32();
                        break;
                    }
                case 5: {
                        message.reserved = reader.uint32();
                        break;
                    }
                case 6: {
                        message.seed = reader.uint32();
                        break;
                    }
                case 7: {
                        message.protocolVersion = reader.uint32();
                        break;
                    }
                case 8: {
                        message.maxPlayers = reader.uint32();
                        break;
                    }
                case 9: {
                        message.tickHz = reader.uint32();
                        break;
                    }
                case 10: {
                        message.p99TickNanos = reader.uint64();
                        break;
                    }
                case 11: {
                        message.maxTickNanos = reader.uint64();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a SessionStatus message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.SessionStatus
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.SessionStatus} SessionStatus
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        SessionStatus.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a SessionStatus message.
         * @function verify
         * @memberof coopgame.SessionStatus
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        SessionStatus.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.sessionId != null && Object.hasOwnProperty.call(message, "sessionId"))
                if (!$util.isString(message.sessionId))
                    return "sessionId: string expected";
            if (message.state != null && Object.hasOwnProperty.call(message, "state"))
                if (!$util.isString(message.state))
                    return "state: string expected";
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (!$util.isInteger(message.tick) && !(message.tick && $util.isInteger(message.tick.low) && $util.isInteger(message.tick.high)))
                    return "tick: integer|Long expected";
            if (message.players != null && Object.hasOwnProperty.call(message, "players"))
                if (!$util.isInteger(message.players))
                    return "players: integer expected";
            if (message.reserved != null && Object.hasOwnProperty.call(message, "reserved"))
                if (!$util.isInteger(message.reserved))
                    return "reserved: integer expected";
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                if (!$util.isInteger(message.seed))
                    return "seed: integer expected";
            if (message.protocolVersion != null && Object.hasOwnProperty.call(message, "protocolVersion"))
                if (!$util.isInteger(message.protocolVersion))
                    return "protocolVersion: integer expected";
            if (message.maxPlayers != null && Object.hasOwnProperty.call(message, "maxPlayers"))
                if (!$util.isInteger(message.maxPlayers))
                    return "maxPlayers: integer expected";
            if (message.tickHz != null && Object.hasOwnProperty.call(message, "tickHz"))
                if (!$util.isInteger(message.tickHz))
                    return "tickHz: integer expected";
            if (message.p99TickNanos != null && Object.hasOwnProperty.call(message, "p99TickNanos"))
                if (!$util.isInteger(message.p99TickNanos) && !(message.p99TickNanos && $util.isInteger(message.p99TickNanos.low) && $util.isInteger(message.p99TickNanos.high)))
                    return "p99TickNanos: integer|Long expected";
            if (message.maxTickNanos != null && Object.hasOwnProperty.call(message, "maxTickNanos"))
                if (!$util.isInteger(message.maxTickNanos) && !(message.maxTickNanos && $util.isInteger(message.maxTickNanos.low) && $util.isInteger(message.maxTickNanos.high)))
                    return "maxTickNanos: integer|Long expected";
            return null;
        };

        /**
         * Creates a SessionStatus message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.SessionStatus
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.SessionStatus} SessionStatus
         */
        SessionStatus.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.SessionStatus)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.SessionStatus: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.SessionStatus();
            if (object.sessionId != null)
                message.sessionId = String(object.sessionId);
            if (object.state != null)
                message.state = String(object.state);
            if (object.tick != null)
                if ($util.Long)
                    message.tick = $util.Long.fromValue(object.tick, true);
                else if (typeof object.tick === "string")
                    message.tick = parseInt(object.tick, 10);
                else if (typeof object.tick === "number")
                    message.tick = object.tick;
                else if (typeof object.tick === "object")
                    message.tick = new $util.LongBits(object.tick.low >>> 0, object.tick.high >>> 0).toNumber(true);
            if (object.players != null)
                message.players = object.players >>> 0;
            if (object.reserved != null)
                message.reserved = object.reserved >>> 0;
            if (object.seed != null)
                message.seed = object.seed >>> 0;
            if (object.protocolVersion != null)
                message.protocolVersion = object.protocolVersion >>> 0;
            if (object.maxPlayers != null)
                message.maxPlayers = object.maxPlayers >>> 0;
            if (object.tickHz != null)
                message.tickHz = object.tickHz >>> 0;
            if (object.p99TickNanos != null)
                if ($util.Long)
                    message.p99TickNanos = $util.Long.fromValue(object.p99TickNanos, true);
                else if (typeof object.p99TickNanos === "string")
                    message.p99TickNanos = parseInt(object.p99TickNanos, 10);
                else if (typeof object.p99TickNanos === "number")
                    message.p99TickNanos = object.p99TickNanos;
                else if (typeof object.p99TickNanos === "object")
                    message.p99TickNanos = new $util.LongBits(object.p99TickNanos.low >>> 0, object.p99TickNanos.high >>> 0).toNumber(true);
            if (object.maxTickNanos != null)
                if ($util.Long)
                    message.maxTickNanos = $util.Long.fromValue(object.maxTickNanos, true);
                else if (typeof object.maxTickNanos === "string")
                    message.maxTickNanos = parseInt(object.maxTickNanos, 10);
                else if (typeof object.maxTickNanos === "number")
                    message.maxTickNanos = object.maxTickNanos;
                else if (typeof object.maxTickNanos === "object")
                    message.maxTickNanos = new $util.LongBits(object.maxTickNanos.low >>> 0, object.maxTickNanos.high >>> 0).toNumber(true);
            return message;
        };

        /**
         * Creates a plain object from a SessionStatus message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.SessionStatus
         * @static
         * @param {coopgame.SessionStatus} message SessionStatus
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        SessionStatus.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.sessionId = "";
                object.state = "";
                if ($util.Long) {
                    var long = new $util.Long(0, 0, true);
                    object.tick = options.longs === String ? long.toString() : options.longs === Number ? long.toNumber() : typeof BigInt !== "undefined" && options.longs === BigInt ? long.toBigInt() : long;
                } else
                    object.tick = options.longs === String ? "0" : typeof BigInt !== "undefined" && options.longs === BigInt ? BigInt("0") : 0;
                object.players = 0;
                object.reserved = 0;
                object.seed = 0;
                object.protocolVersion = 0;
                object.maxPlayers = 0;
                object.tickHz = 0;
                if ($util.Long) {
                    var long = new $util.Long(0, 0, true);
                    object.p99TickNanos = options.longs === String ? long.toString() : options.longs === Number ? long.toNumber() : typeof BigInt !== "undefined" && options.longs === BigInt ? long.toBigInt() : long;
                } else
                    object.p99TickNanos = options.longs === String ? "0" : typeof BigInt !== "undefined" && options.longs === BigInt ? BigInt("0") : 0;
                if ($util.Long) {
                    var long = new $util.Long(0, 0, true);
                    object.maxTickNanos = options.longs === String ? long.toString() : options.longs === Number ? long.toNumber() : typeof BigInt !== "undefined" && options.longs === BigInt ? long.toBigInt() : long;
                } else
                    object.maxTickNanos = options.longs === String ? "0" : typeof BigInt !== "undefined" && options.longs === BigInt ? BigInt("0") : 0;
            }
            if (message.sessionId != null && Object.hasOwnProperty.call(message, "sessionId"))
                object.sessionId = message.sessionId;
            if (message.state != null && Object.hasOwnProperty.call(message, "state"))
                object.state = message.state;
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (typeof BigInt !== "undefined" && options.longs === BigInt)
                    object.tick = typeof message.tick === "number" ? BigInt(message.tick) : $util.Long.fromBits(message.tick.low >>> 0, message.tick.high >>> 0, true).toBigInt();
                else if (typeof message.tick === "number")
                    object.tick = options.longs === String ? String(message.tick) : message.tick;
                else
                    object.tick = options.longs === String ? $util.Long.prototype.toString.call(message.tick) : options.longs === Number ? new $util.LongBits(message.tick.low >>> 0, message.tick.high >>> 0).toNumber(true) : message.tick;
            if (message.players != null && Object.hasOwnProperty.call(message, "players"))
                object.players = message.players;
            if (message.reserved != null && Object.hasOwnProperty.call(message, "reserved"))
                object.reserved = message.reserved;
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                object.seed = message.seed;
            if (message.protocolVersion != null && Object.hasOwnProperty.call(message, "protocolVersion"))
                object.protocolVersion = message.protocolVersion;
            if (message.maxPlayers != null && Object.hasOwnProperty.call(message, "maxPlayers"))
                object.maxPlayers = message.maxPlayers;
            if (message.tickHz != null && Object.hasOwnProperty.call(message, "tickHz"))
                object.tickHz = message.tickHz;
            if (message.p99TickNanos != null && Object.hasOwnProperty.call(message, "p99TickNanos"))
                if (typeof BigInt !== "undefined" && options.longs === BigInt)
                    object.p99TickNanos = typeof message.p99TickNanos === "number" ? BigInt(message.p99TickNanos) : $util.Long.fromBits(message.p99TickNanos.low >>> 0, message.p99TickNanos.high >>> 0, true).toBigInt();
                else if (typeof message.p99TickNanos === "number")
                    object.p99TickNanos = options.longs === String ? String(message.p99TickNanos) : message.p99TickNanos;
                else
                    object.p99TickNanos = options.longs === String ? $util.Long.prototype.toString.call(message.p99TickNanos) : options.longs === Number ? new $util.LongBits(message.p99TickNanos.low >>> 0, message.p99TickNanos.high >>> 0).toNumber(true) : message.p99TickNanos;
            if (message.maxTickNanos != null && Object.hasOwnProperty.call(message, "maxTickNanos"))
                if (typeof BigInt !== "undefined" && options.longs === BigInt)
                    object.maxTickNanos = typeof message.maxTickNanos === "number" ? BigInt(message.maxTickNanos) : $util.Long.fromBits(message.maxTickNanos.low >>> 0, message.maxTickNanos.high >>> 0, true).toBigInt();
                else if (typeof message.maxTickNanos === "number")
                    object.maxTickNanos = options.longs === String ? String(message.maxTickNanos) : message.maxTickNanos;
                else
                    object.maxTickNanos = options.longs === String ? $util.Long.prototype.toString.call(message.maxTickNanos) : options.longs === Number ? new $util.LongBits(message.maxTickNanos.low >>> 0, message.maxTickNanos.high >>> 0).toNumber(true) : message.maxTickNanos;
            return object;
        };

        /**
         * Converts this SessionStatus to JSON.
         * @function toJSON
         * @memberof coopgame.SessionStatus
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        SessionStatus.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for SessionStatus
         * @function getTypeUrl
         * @memberof coopgame.SessionStatus
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        SessionStatus.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.SessionStatus";
        };

        return SessionStatus;
    })();

    coopgame.SessionList = (function() {

        /**
         * Properties of a SessionList.
         * @memberof coopgame
         * @interface ISessionList
         * @property {number|null} [count] SessionList count
         * @property {number|null} [protocolVersion] SessionList protocolVersion
         */

        /**
         * Constructs a new SessionList.
         * @memberof coopgame
         * @classdesc Represents a SessionList.
         * @implements ISessionList
         * @constructor
         * @param {coopgame.ISessionList=} [properties] Properties to set
         */
        function SessionList(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * SessionList count.
         * @member {number} count
         * @memberof coopgame.SessionList
         * @instance
         */
        SessionList.prototype.count = 0;

        /**
         * SessionList protocolVersion.
         * @member {number} protocolVersion
         * @memberof coopgame.SessionList
         * @instance
         */
        SessionList.prototype.protocolVersion = 0;

        /**
         * Creates a new SessionList instance using the specified properties.
         * @function create
         * @memberof coopgame.SessionList
         * @static
         * @param {coopgame.ISessionList=} [properties] Properties to set
         * @returns {coopgame.SessionList} SessionList instance
         */
        SessionList.create = function create(properties) {
            return new SessionList(properties);
        };

        /**
         * Encodes the specified SessionList message. Does not implicitly {@link coopgame.SessionList.verify|verify} messages.
         * @function encode
         * @memberof coopgame.SessionList
         * @static
         * @param {coopgame.ISessionList} message SessionList message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        SessionList.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.count != null && Object.hasOwnProperty.call(message, "count"))
                writer.uint32(/* id 1, wireType 0 =*/8).uint32(message.count);
            if (message.protocolVersion != null && Object.hasOwnProperty.call(message, "protocolVersion"))
                writer.uint32(/* id 2, wireType 0 =*/16).uint32(message.protocolVersion);
            return writer;
        };

        /**
         * Encodes the specified SessionList message, length delimited. Does not implicitly {@link coopgame.SessionList.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.SessionList
         * @static
         * @param {coopgame.ISessionList} message SessionList message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        SessionList.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a SessionList message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.SessionList
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.SessionList} SessionList
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        SessionList.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.SessionList();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.count = reader.uint32();
                        break;
                    }
                case 2: {
                        message.protocolVersion = reader.uint32();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a SessionList message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.SessionList
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.SessionList} SessionList
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        SessionList.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a SessionList message.
         * @function verify
         * @memberof coopgame.SessionList
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        SessionList.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.count != null && Object.hasOwnProperty.call(message, "count"))
                if (!$util.isInteger(message.count))
                    return "count: integer expected";
            if (message.protocolVersion != null && Object.hasOwnProperty.call(message, "protocolVersion"))
                if (!$util.isInteger(message.protocolVersion))
                    return "protocolVersion: integer expected";
            return null;
        };

        /**
         * Creates a SessionList message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.SessionList
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.SessionList} SessionList
         */
        SessionList.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.SessionList)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.SessionList: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.SessionList();
            if (object.count != null)
                message.count = object.count >>> 0;
            if (object.protocolVersion != null)
                message.protocolVersion = object.protocolVersion >>> 0;
            return message;
        };

        /**
         * Creates a plain object from a SessionList message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.SessionList
         * @static
         * @param {coopgame.SessionList} message SessionList
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        SessionList.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.count = 0;
                object.protocolVersion = 0;
            }
            if (message.count != null && Object.hasOwnProperty.call(message, "count"))
                object.count = message.count;
            if (message.protocolVersion != null && Object.hasOwnProperty.call(message, "protocolVersion"))
                object.protocolVersion = message.protocolVersion;
            return object;
        };

        /**
         * Converts this SessionList to JSON.
         * @function toJSON
         * @memberof coopgame.SessionList
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        SessionList.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for SessionList
         * @function getTypeUrl
         * @memberof coopgame.SessionList
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        SessionList.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.SessionList";
        };

        return SessionList;
    })();

    coopgame.Vec2 = (function() {

        /**
         * Properties of a Vec2.
         * @memberof coopgame
         * @interface IVec2
         * @property {number|null} [x] Vec2 x
         * @property {number|null} [y] Vec2 y
         */

        /**
         * Constructs a new Vec2.
         * @memberof coopgame
         * @classdesc Represents a Vec2.
         * @implements IVec2
         * @constructor
         * @param {coopgame.IVec2=} [properties] Properties to set
         */
        function Vec2(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * Vec2 x.
         * @member {number} x
         * @memberof coopgame.Vec2
         * @instance
         */
        Vec2.prototype.x = 0;

        /**
         * Vec2 y.
         * @member {number} y
         * @memberof coopgame.Vec2
         * @instance
         */
        Vec2.prototype.y = 0;

        /**
         * Creates a new Vec2 instance using the specified properties.
         * @function create
         * @memberof coopgame.Vec2
         * @static
         * @param {coopgame.IVec2=} [properties] Properties to set
         * @returns {coopgame.Vec2} Vec2 instance
         */
        Vec2.create = function create(properties) {
            return new Vec2(properties);
        };

        /**
         * Encodes the specified Vec2 message. Does not implicitly {@link coopgame.Vec2.verify|verify} messages.
         * @function encode
         * @memberof coopgame.Vec2
         * @static
         * @param {coopgame.IVec2} message Vec2 message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        Vec2.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.x != null && Object.hasOwnProperty.call(message, "x"))
                writer.uint32(/* id 1, wireType 0 =*/8).sint32(message.x);
            if (message.y != null && Object.hasOwnProperty.call(message, "y"))
                writer.uint32(/* id 2, wireType 0 =*/16).sint32(message.y);
            return writer;
        };

        /**
         * Encodes the specified Vec2 message, length delimited. Does not implicitly {@link coopgame.Vec2.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.Vec2
         * @static
         * @param {coopgame.IVec2} message Vec2 message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        Vec2.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a Vec2 message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.Vec2
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.Vec2} Vec2
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        Vec2.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.Vec2();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.x = reader.sint32();
                        break;
                    }
                case 2: {
                        message.y = reader.sint32();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a Vec2 message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.Vec2
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.Vec2} Vec2
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        Vec2.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a Vec2 message.
         * @function verify
         * @memberof coopgame.Vec2
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        Vec2.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.x != null && Object.hasOwnProperty.call(message, "x"))
                if (!$util.isInteger(message.x))
                    return "x: integer expected";
            if (message.y != null && Object.hasOwnProperty.call(message, "y"))
                if (!$util.isInteger(message.y))
                    return "y: integer expected";
            return null;
        };

        /**
         * Creates a Vec2 message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.Vec2
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.Vec2} Vec2
         */
        Vec2.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.Vec2)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.Vec2: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.Vec2();
            if (object.x != null)
                message.x = object.x | 0;
            if (object.y != null)
                message.y = object.y | 0;
            return message;
        };

        /**
         * Creates a plain object from a Vec2 message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.Vec2
         * @static
         * @param {coopgame.Vec2} message Vec2
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        Vec2.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.x = 0;
                object.y = 0;
            }
            if (message.x != null && Object.hasOwnProperty.call(message, "x"))
                object.x = message.x;
            if (message.y != null && Object.hasOwnProperty.call(message, "y"))
                object.y = message.y;
            return object;
        };

        /**
         * Converts this Vec2 to JSON.
         * @function toJSON
         * @memberof coopgame.Vec2
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        Vec2.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for Vec2
         * @function getTypeUrl
         * @memberof coopgame.Vec2
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        Vec2.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.Vec2";
        };

        return Vec2;
    })();

    coopgame.WeaponSlot = (function() {

        /**
         * Properties of a WeaponSlot.
         * @memberof coopgame
         * @interface IWeaponSlot
         * @property {string|null} [weaponId] WeaponSlot weaponId
         * @property {string|null} [displayName] WeaponSlot displayName
         * @property {boolean|null} [twoHanded] WeaponSlot twoHanded
         * @property {number|null} [damagePermille] WeaponSlot damagePermille
         * @property {number|null} [ratePermille] WeaponSlot ratePermille
         * @property {boolean|null} [autoFire] WeaponSlot autoFire
         * @property {number|null} [magazineSize] WeaponSlot magazineSize
         * @property {number|null} [reloadTicks] WeaponSlot reloadTicks
         */

        /**
         * Constructs a new WeaponSlot.
         * @memberof coopgame
         * @classdesc Represents a WeaponSlot.
         * @implements IWeaponSlot
         * @constructor
         * @param {coopgame.IWeaponSlot=} [properties] Properties to set
         */
        function WeaponSlot(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * WeaponSlot weaponId.
         * @member {string} weaponId
         * @memberof coopgame.WeaponSlot
         * @instance
         */
        WeaponSlot.prototype.weaponId = "";

        /**
         * WeaponSlot displayName.
         * @member {string} displayName
         * @memberof coopgame.WeaponSlot
         * @instance
         */
        WeaponSlot.prototype.displayName = "";

        /**
         * WeaponSlot twoHanded.
         * @member {boolean} twoHanded
         * @memberof coopgame.WeaponSlot
         * @instance
         */
        WeaponSlot.prototype.twoHanded = false;

        /**
         * WeaponSlot damagePermille.
         * @member {number} damagePermille
         * @memberof coopgame.WeaponSlot
         * @instance
         */
        WeaponSlot.prototype.damagePermille = 0;

        /**
         * WeaponSlot ratePermille.
         * @member {number} ratePermille
         * @memberof coopgame.WeaponSlot
         * @instance
         */
        WeaponSlot.prototype.ratePermille = 0;

        /**
         * WeaponSlot autoFire.
         * @member {boolean} autoFire
         * @memberof coopgame.WeaponSlot
         * @instance
         */
        WeaponSlot.prototype.autoFire = false;

        /**
         * WeaponSlot magazineSize.
         * @member {number} magazineSize
         * @memberof coopgame.WeaponSlot
         * @instance
         */
        WeaponSlot.prototype.magazineSize = 0;

        /**
         * WeaponSlot reloadTicks.
         * @member {number} reloadTicks
         * @memberof coopgame.WeaponSlot
         * @instance
         */
        WeaponSlot.prototype.reloadTicks = 0;

        /**
         * Creates a new WeaponSlot instance using the specified properties.
         * @function create
         * @memberof coopgame.WeaponSlot
         * @static
         * @param {coopgame.IWeaponSlot=} [properties] Properties to set
         * @returns {coopgame.WeaponSlot} WeaponSlot instance
         */
        WeaponSlot.create = function create(properties) {
            return new WeaponSlot(properties);
        };

        /**
         * Encodes the specified WeaponSlot message. Does not implicitly {@link coopgame.WeaponSlot.verify|verify} messages.
         * @function encode
         * @memberof coopgame.WeaponSlot
         * @static
         * @param {coopgame.IWeaponSlot} message WeaponSlot message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        WeaponSlot.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.weaponId != null && Object.hasOwnProperty.call(message, "weaponId"))
                writer.uint32(/* id 1, wireType 2 =*/10).string(message.weaponId);
            if (message.displayName != null && Object.hasOwnProperty.call(message, "displayName"))
                writer.uint32(/* id 2, wireType 2 =*/18).string(message.displayName);
            if (message.twoHanded != null && Object.hasOwnProperty.call(message, "twoHanded"))
                writer.uint32(/* id 3, wireType 0 =*/24).bool(message.twoHanded);
            if (message.damagePermille != null && Object.hasOwnProperty.call(message, "damagePermille"))
                writer.uint32(/* id 4, wireType 0 =*/32).sint32(message.damagePermille);
            if (message.ratePermille != null && Object.hasOwnProperty.call(message, "ratePermille"))
                writer.uint32(/* id 5, wireType 0 =*/40).sint32(message.ratePermille);
            if (message.autoFire != null && Object.hasOwnProperty.call(message, "autoFire"))
                writer.uint32(/* id 6, wireType 0 =*/48).bool(message.autoFire);
            if (message.magazineSize != null && Object.hasOwnProperty.call(message, "magazineSize"))
                writer.uint32(/* id 7, wireType 0 =*/56).uint32(message.magazineSize);
            if (message.reloadTicks != null && Object.hasOwnProperty.call(message, "reloadTicks"))
                writer.uint32(/* id 8, wireType 0 =*/64).uint32(message.reloadTicks);
            return writer;
        };

        /**
         * Encodes the specified WeaponSlot message, length delimited. Does not implicitly {@link coopgame.WeaponSlot.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.WeaponSlot
         * @static
         * @param {coopgame.IWeaponSlot} message WeaponSlot message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        WeaponSlot.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a WeaponSlot message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.WeaponSlot
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.WeaponSlot} WeaponSlot
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        WeaponSlot.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.WeaponSlot();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.weaponId = reader.string();
                        break;
                    }
                case 2: {
                        message.displayName = reader.string();
                        break;
                    }
                case 3: {
                        message.twoHanded = reader.bool();
                        break;
                    }
                case 4: {
                        message.damagePermille = reader.sint32();
                        break;
                    }
                case 5: {
                        message.ratePermille = reader.sint32();
                        break;
                    }
                case 6: {
                        message.autoFire = reader.bool();
                        break;
                    }
                case 7: {
                        message.magazineSize = reader.uint32();
                        break;
                    }
                case 8: {
                        message.reloadTicks = reader.uint32();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a WeaponSlot message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.WeaponSlot
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.WeaponSlot} WeaponSlot
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        WeaponSlot.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a WeaponSlot message.
         * @function verify
         * @memberof coopgame.WeaponSlot
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        WeaponSlot.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.weaponId != null && Object.hasOwnProperty.call(message, "weaponId"))
                if (!$util.isString(message.weaponId))
                    return "weaponId: string expected";
            if (message.displayName != null && Object.hasOwnProperty.call(message, "displayName"))
                if (!$util.isString(message.displayName))
                    return "displayName: string expected";
            if (message.twoHanded != null && Object.hasOwnProperty.call(message, "twoHanded"))
                if (typeof message.twoHanded !== "boolean")
                    return "twoHanded: boolean expected";
            if (message.damagePermille != null && Object.hasOwnProperty.call(message, "damagePermille"))
                if (!$util.isInteger(message.damagePermille))
                    return "damagePermille: integer expected";
            if (message.ratePermille != null && Object.hasOwnProperty.call(message, "ratePermille"))
                if (!$util.isInteger(message.ratePermille))
                    return "ratePermille: integer expected";
            if (message.autoFire != null && Object.hasOwnProperty.call(message, "autoFire"))
                if (typeof message.autoFire !== "boolean")
                    return "autoFire: boolean expected";
            if (message.magazineSize != null && Object.hasOwnProperty.call(message, "magazineSize"))
                if (!$util.isInteger(message.magazineSize))
                    return "magazineSize: integer expected";
            if (message.reloadTicks != null && Object.hasOwnProperty.call(message, "reloadTicks"))
                if (!$util.isInteger(message.reloadTicks))
                    return "reloadTicks: integer expected";
            return null;
        };

        /**
         * Creates a WeaponSlot message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.WeaponSlot
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.WeaponSlot} WeaponSlot
         */
        WeaponSlot.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.WeaponSlot)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.WeaponSlot: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.WeaponSlot();
            if (object.weaponId != null)
                message.weaponId = String(object.weaponId);
            if (object.displayName != null)
                message.displayName = String(object.displayName);
            if (object.twoHanded != null)
                message.twoHanded = Boolean(object.twoHanded);
            if (object.damagePermille != null)
                message.damagePermille = object.damagePermille | 0;
            if (object.ratePermille != null)
                message.ratePermille = object.ratePermille | 0;
            if (object.autoFire != null)
                message.autoFire = Boolean(object.autoFire);
            if (object.magazineSize != null)
                message.magazineSize = object.magazineSize >>> 0;
            if (object.reloadTicks != null)
                message.reloadTicks = object.reloadTicks >>> 0;
            return message;
        };

        /**
         * Creates a plain object from a WeaponSlot message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.WeaponSlot
         * @static
         * @param {coopgame.WeaponSlot} message WeaponSlot
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        WeaponSlot.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.weaponId = "";
                object.displayName = "";
                object.twoHanded = false;
                object.damagePermille = 0;
                object.ratePermille = 0;
                object.autoFire = false;
                object.magazineSize = 0;
                object.reloadTicks = 0;
            }
            if (message.weaponId != null && Object.hasOwnProperty.call(message, "weaponId"))
                object.weaponId = message.weaponId;
            if (message.displayName != null && Object.hasOwnProperty.call(message, "displayName"))
                object.displayName = message.displayName;
            if (message.twoHanded != null && Object.hasOwnProperty.call(message, "twoHanded"))
                object.twoHanded = message.twoHanded;
            if (message.damagePermille != null && Object.hasOwnProperty.call(message, "damagePermille"))
                object.damagePermille = message.damagePermille;
            if (message.ratePermille != null && Object.hasOwnProperty.call(message, "ratePermille"))
                object.ratePermille = message.ratePermille;
            if (message.autoFire != null && Object.hasOwnProperty.call(message, "autoFire"))
                object.autoFire = message.autoFire;
            if (message.magazineSize != null && Object.hasOwnProperty.call(message, "magazineSize"))
                object.magazineSize = message.magazineSize;
            if (message.reloadTicks != null && Object.hasOwnProperty.call(message, "reloadTicks"))
                object.reloadTicks = message.reloadTicks;
            return object;
        };

        /**
         * Converts this WeaponSlot to JSON.
         * @function toJSON
         * @memberof coopgame.WeaponSlot
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        WeaponSlot.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for WeaponSlot
         * @function getTypeUrl
         * @memberof coopgame.WeaponSlot
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        WeaponSlot.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.WeaponSlot";
        };

        return WeaponSlot;
    })();

    coopgame.StatBlock = (function() {

        /**
         * Properties of a StatBlock.
         * @memberof coopgame
         * @interface IStatBlock
         * @property {number|null} [health] StatBlock health
         * @property {number|null} [massGrams] StatBlock massGrams
         * @property {number|null} [movePermille] StatBlock movePermille
         * @property {number|null} [jumpPermille] StatBlock jumpPermille
         */

        /**
         * Constructs a new StatBlock.
         * @memberof coopgame
         * @classdesc Represents a StatBlock.
         * @implements IStatBlock
         * @constructor
         * @param {coopgame.IStatBlock=} [properties] Properties to set
         */
        function StatBlock(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * StatBlock health.
         * @member {number} health
         * @memberof coopgame.StatBlock
         * @instance
         */
        StatBlock.prototype.health = 0;

        /**
         * StatBlock massGrams.
         * @member {number} massGrams
         * @memberof coopgame.StatBlock
         * @instance
         */
        StatBlock.prototype.massGrams = 0;

        /**
         * StatBlock movePermille.
         * @member {number} movePermille
         * @memberof coopgame.StatBlock
         * @instance
         */
        StatBlock.prototype.movePermille = 0;

        /**
         * StatBlock jumpPermille.
         * @member {number} jumpPermille
         * @memberof coopgame.StatBlock
         * @instance
         */
        StatBlock.prototype.jumpPermille = 0;

        /**
         * Creates a new StatBlock instance using the specified properties.
         * @function create
         * @memberof coopgame.StatBlock
         * @static
         * @param {coopgame.IStatBlock=} [properties] Properties to set
         * @returns {coopgame.StatBlock} StatBlock instance
         */
        StatBlock.create = function create(properties) {
            return new StatBlock(properties);
        };

        /**
         * Encodes the specified StatBlock message. Does not implicitly {@link coopgame.StatBlock.verify|verify} messages.
         * @function encode
         * @memberof coopgame.StatBlock
         * @static
         * @param {coopgame.IStatBlock} message StatBlock message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        StatBlock.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.health != null && Object.hasOwnProperty.call(message, "health"))
                writer.uint32(/* id 1, wireType 0 =*/8).sint32(message.health);
            if (message.massGrams != null && Object.hasOwnProperty.call(message, "massGrams"))
                writer.uint32(/* id 2, wireType 0 =*/16).sint32(message.massGrams);
            if (message.movePermille != null && Object.hasOwnProperty.call(message, "movePermille"))
                writer.uint32(/* id 3, wireType 0 =*/24).sint32(message.movePermille);
            if (message.jumpPermille != null && Object.hasOwnProperty.call(message, "jumpPermille"))
                writer.uint32(/* id 4, wireType 0 =*/32).sint32(message.jumpPermille);
            return writer;
        };

        /**
         * Encodes the specified StatBlock message, length delimited. Does not implicitly {@link coopgame.StatBlock.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.StatBlock
         * @static
         * @param {coopgame.IStatBlock} message StatBlock message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        StatBlock.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a StatBlock message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.StatBlock
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.StatBlock} StatBlock
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        StatBlock.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.StatBlock();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.health = reader.sint32();
                        break;
                    }
                case 2: {
                        message.massGrams = reader.sint32();
                        break;
                    }
                case 3: {
                        message.movePermille = reader.sint32();
                        break;
                    }
                case 4: {
                        message.jumpPermille = reader.sint32();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a StatBlock message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.StatBlock
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.StatBlock} StatBlock
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        StatBlock.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a StatBlock message.
         * @function verify
         * @memberof coopgame.StatBlock
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        StatBlock.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.health != null && Object.hasOwnProperty.call(message, "health"))
                if (!$util.isInteger(message.health))
                    return "health: integer expected";
            if (message.massGrams != null && Object.hasOwnProperty.call(message, "massGrams"))
                if (!$util.isInteger(message.massGrams))
                    return "massGrams: integer expected";
            if (message.movePermille != null && Object.hasOwnProperty.call(message, "movePermille"))
                if (!$util.isInteger(message.movePermille))
                    return "movePermille: integer expected";
            if (message.jumpPermille != null && Object.hasOwnProperty.call(message, "jumpPermille"))
                if (!$util.isInteger(message.jumpPermille))
                    return "jumpPermille: integer expected";
            return null;
        };

        /**
         * Creates a StatBlock message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.StatBlock
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.StatBlock} StatBlock
         */
        StatBlock.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.StatBlock)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.StatBlock: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.StatBlock();
            if (object.health != null)
                message.health = object.health | 0;
            if (object.massGrams != null)
                message.massGrams = object.massGrams | 0;
            if (object.movePermille != null)
                message.movePermille = object.movePermille | 0;
            if (object.jumpPermille != null)
                message.jumpPermille = object.jumpPermille | 0;
            return message;
        };

        /**
         * Creates a plain object from a StatBlock message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.StatBlock
         * @static
         * @param {coopgame.StatBlock} message StatBlock
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        StatBlock.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.health = 0;
                object.massGrams = 0;
                object.movePermille = 0;
                object.jumpPermille = 0;
            }
            if (message.health != null && Object.hasOwnProperty.call(message, "health"))
                object.health = message.health;
            if (message.massGrams != null && Object.hasOwnProperty.call(message, "massGrams"))
                object.massGrams = message.massGrams;
            if (message.movePermille != null && Object.hasOwnProperty.call(message, "movePermille"))
                object.movePermille = message.movePermille;
            if (message.jumpPermille != null && Object.hasOwnProperty.call(message, "jumpPermille"))
                object.jumpPermille = message.jumpPermille;
            return object;
        };

        /**
         * Converts this StatBlock to JSON.
         * @function toJSON
         * @memberof coopgame.StatBlock
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        StatBlock.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for StatBlock
         * @function getTypeUrl
         * @memberof coopgame.StatBlock
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        StatBlock.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.StatBlock";
        };

        return StatBlock;
    })();

    coopgame.SpriteConfig = (function() {

        /**
         * Properties of a SpriteConfig.
         * @memberof coopgame
         * @interface ISpriteConfig
         * @property {string|null} [race] SpriteConfig race
         * @property {string|null} [role] SpriteConfig role
         * @property {string|null} [palette] SpriteConfig palette
         * @property {number|null} [spriteSeed] SpriteConfig spriteSeed
         * @property {Array.<string>|null} [parts] SpriteConfig parts
         */

        /**
         * Constructs a new SpriteConfig.
         * @memberof coopgame
         * @classdesc Represents a SpriteConfig.
         * @implements ISpriteConfig
         * @constructor
         * @param {coopgame.ISpriteConfig=} [properties] Properties to set
         */
        function SpriteConfig(properties) {
            this.parts = [];
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * SpriteConfig race.
         * @member {string} race
         * @memberof coopgame.SpriteConfig
         * @instance
         */
        SpriteConfig.prototype.race = "";

        /**
         * SpriteConfig role.
         * @member {string} role
         * @memberof coopgame.SpriteConfig
         * @instance
         */
        SpriteConfig.prototype.role = "";

        /**
         * SpriteConfig palette.
         * @member {string} palette
         * @memberof coopgame.SpriteConfig
         * @instance
         */
        SpriteConfig.prototype.palette = "";

        /**
         * SpriteConfig spriteSeed.
         * @member {number} spriteSeed
         * @memberof coopgame.SpriteConfig
         * @instance
         */
        SpriteConfig.prototype.spriteSeed = 0;

        /**
         * SpriteConfig parts.
         * @member {Array.<string>} parts
         * @memberof coopgame.SpriteConfig
         * @instance
         */
        SpriteConfig.prototype.parts = $util.emptyArray;

        /**
         * Creates a new SpriteConfig instance using the specified properties.
         * @function create
         * @memberof coopgame.SpriteConfig
         * @static
         * @param {coopgame.ISpriteConfig=} [properties] Properties to set
         * @returns {coopgame.SpriteConfig} SpriteConfig instance
         */
        SpriteConfig.create = function create(properties) {
            return new SpriteConfig(properties);
        };

        /**
         * Encodes the specified SpriteConfig message. Does not implicitly {@link coopgame.SpriteConfig.verify|verify} messages.
         * @function encode
         * @memberof coopgame.SpriteConfig
         * @static
         * @param {coopgame.ISpriteConfig} message SpriteConfig message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        SpriteConfig.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.race != null && Object.hasOwnProperty.call(message, "race"))
                writer.uint32(/* id 1, wireType 2 =*/10).string(message.race);
            if (message.role != null && Object.hasOwnProperty.call(message, "role"))
                writer.uint32(/* id 2, wireType 2 =*/18).string(message.role);
            if (message.palette != null && Object.hasOwnProperty.call(message, "palette"))
                writer.uint32(/* id 3, wireType 2 =*/26).string(message.palette);
            if (message.spriteSeed != null && Object.hasOwnProperty.call(message, "spriteSeed"))
                writer.uint32(/* id 4, wireType 0 =*/32).uint32(message.spriteSeed);
            if (message.parts != null && message.parts.length)
                for (var i = 0; i < message.parts.length; ++i)
                    writer.uint32(/* id 5, wireType 2 =*/42).string(message.parts[i]);
            return writer;
        };

        /**
         * Encodes the specified SpriteConfig message, length delimited. Does not implicitly {@link coopgame.SpriteConfig.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.SpriteConfig
         * @static
         * @param {coopgame.ISpriteConfig} message SpriteConfig message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        SpriteConfig.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a SpriteConfig message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.SpriteConfig
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.SpriteConfig} SpriteConfig
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        SpriteConfig.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.SpriteConfig();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.race = reader.string();
                        break;
                    }
                case 2: {
                        message.role = reader.string();
                        break;
                    }
                case 3: {
                        message.palette = reader.string();
                        break;
                    }
                case 4: {
                        message.spriteSeed = reader.uint32();
                        break;
                    }
                case 5: {
                        if (!(message.parts && message.parts.length))
                            message.parts = [];
                        message.parts.push(reader.string());
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a SpriteConfig message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.SpriteConfig
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.SpriteConfig} SpriteConfig
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        SpriteConfig.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a SpriteConfig message.
         * @function verify
         * @memberof coopgame.SpriteConfig
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        SpriteConfig.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.race != null && Object.hasOwnProperty.call(message, "race"))
                if (!$util.isString(message.race))
                    return "race: string expected";
            if (message.role != null && Object.hasOwnProperty.call(message, "role"))
                if (!$util.isString(message.role))
                    return "role: string expected";
            if (message.palette != null && Object.hasOwnProperty.call(message, "palette"))
                if (!$util.isString(message.palette))
                    return "palette: string expected";
            if (message.spriteSeed != null && Object.hasOwnProperty.call(message, "spriteSeed"))
                if (!$util.isInteger(message.spriteSeed))
                    return "spriteSeed: integer expected";
            if (message.parts != null && Object.hasOwnProperty.call(message, "parts")) {
                if (!Array.isArray(message.parts))
                    return "parts: array expected";
                for (var i = 0; i < message.parts.length; ++i)
                    if (!$util.isString(message.parts[i]))
                        return "parts: string[] expected";
            }
            return null;
        };

        /**
         * Creates a SpriteConfig message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.SpriteConfig
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.SpriteConfig} SpriteConfig
         */
        SpriteConfig.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.SpriteConfig)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.SpriteConfig: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.SpriteConfig();
            if (object.race != null)
                message.race = String(object.race);
            if (object.role != null)
                message.role = String(object.role);
            if (object.palette != null)
                message.palette = String(object.palette);
            if (object.spriteSeed != null)
                message.spriteSeed = object.spriteSeed >>> 0;
            if (object.parts) {
                if (!Array.isArray(object.parts))
                    throw TypeError(".coopgame.SpriteConfig.parts: array expected");
                message.parts = [];
                for (var i = 0; i < object.parts.length; ++i)
                    message.parts[i] = String(object.parts[i]);
            }
            return message;
        };

        /**
         * Creates a plain object from a SpriteConfig message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.SpriteConfig
         * @static
         * @param {coopgame.SpriteConfig} message SpriteConfig
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        SpriteConfig.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.arrays || options.defaults)
                object.parts = [];
            if (options.defaults) {
                object.race = "";
                object.role = "";
                object.palette = "";
                object.spriteSeed = 0;
            }
            if (message.race != null && Object.hasOwnProperty.call(message, "race"))
                object.race = message.race;
            if (message.role != null && Object.hasOwnProperty.call(message, "role"))
                object.role = message.role;
            if (message.palette != null && Object.hasOwnProperty.call(message, "palette"))
                object.palette = message.palette;
            if (message.spriteSeed != null && Object.hasOwnProperty.call(message, "spriteSeed"))
                object.spriteSeed = message.spriteSeed;
            if (message.parts && message.parts.length) {
                object.parts = [];
                for (var j = 0; j < message.parts.length; ++j)
                    object.parts[j] = message.parts[j];
            }
            return object;
        };

        /**
         * Converts this SpriteConfig to JSON.
         * @function toJSON
         * @memberof coopgame.SpriteConfig
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        SpriteConfig.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for SpriteConfig
         * @function getTypeUrl
         * @memberof coopgame.SpriteConfig
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        SpriteConfig.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.SpriteConfig";
        };

        return SpriteConfig;
    })();

    coopgame.CharacterConfig = (function() {

        /**
         * Properties of a CharacterConfig.
         * @memberof coopgame
         * @interface ICharacterConfig
         * @property {number|null} [configSeed] CharacterConfig configSeed
         * @property {string|null} [archetype] CharacterConfig archetype
         * @property {string|null} [race] CharacterConfig race
         * @property {coopgame.IWeaponSlot|null} [primary] CharacterConfig primary
         * @property {coopgame.IWeaponSlot|null} [secondary] CharacterConfig secondary
         * @property {coopgame.IStatBlock|null} [stats] CharacterConfig stats
         * @property {coopgame.ISpriteConfig|null} [sprite] CharacterConfig sprite
         */

        /**
         * Constructs a new CharacterConfig.
         * @memberof coopgame
         * @classdesc Represents a CharacterConfig.
         * @implements ICharacterConfig
         * @constructor
         * @param {coopgame.ICharacterConfig=} [properties] Properties to set
         */
        function CharacterConfig(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * CharacterConfig configSeed.
         * @member {number} configSeed
         * @memberof coopgame.CharacterConfig
         * @instance
         */
        CharacterConfig.prototype.configSeed = 0;

        /**
         * CharacterConfig archetype.
         * @member {string} archetype
         * @memberof coopgame.CharacterConfig
         * @instance
         */
        CharacterConfig.prototype.archetype = "";

        /**
         * CharacterConfig race.
         * @member {string} race
         * @memberof coopgame.CharacterConfig
         * @instance
         */
        CharacterConfig.prototype.race = "";

        /**
         * CharacterConfig primary.
         * @member {coopgame.IWeaponSlot|null|undefined} primary
         * @memberof coopgame.CharacterConfig
         * @instance
         */
        CharacterConfig.prototype.primary = null;

        /**
         * CharacterConfig secondary.
         * @member {coopgame.IWeaponSlot|null|undefined} secondary
         * @memberof coopgame.CharacterConfig
         * @instance
         */
        CharacterConfig.prototype.secondary = null;

        /**
         * CharacterConfig stats.
         * @member {coopgame.IStatBlock|null|undefined} stats
         * @memberof coopgame.CharacterConfig
         * @instance
         */
        CharacterConfig.prototype.stats = null;

        /**
         * CharacterConfig sprite.
         * @member {coopgame.ISpriteConfig|null|undefined} sprite
         * @memberof coopgame.CharacterConfig
         * @instance
         */
        CharacterConfig.prototype.sprite = null;

        /**
         * Creates a new CharacterConfig instance using the specified properties.
         * @function create
         * @memberof coopgame.CharacterConfig
         * @static
         * @param {coopgame.ICharacterConfig=} [properties] Properties to set
         * @returns {coopgame.CharacterConfig} CharacterConfig instance
         */
        CharacterConfig.create = function create(properties) {
            return new CharacterConfig(properties);
        };

        /**
         * Encodes the specified CharacterConfig message. Does not implicitly {@link coopgame.CharacterConfig.verify|verify} messages.
         * @function encode
         * @memberof coopgame.CharacterConfig
         * @static
         * @param {coopgame.ICharacterConfig} message CharacterConfig message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        CharacterConfig.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.configSeed != null && Object.hasOwnProperty.call(message, "configSeed"))
                writer.uint32(/* id 1, wireType 0 =*/8).uint32(message.configSeed);
            if (message.archetype != null && Object.hasOwnProperty.call(message, "archetype"))
                writer.uint32(/* id 2, wireType 2 =*/18).string(message.archetype);
            if (message.race != null && Object.hasOwnProperty.call(message, "race"))
                writer.uint32(/* id 3, wireType 2 =*/26).string(message.race);
            if (message.primary != null && Object.hasOwnProperty.call(message, "primary"))
                $root.coopgame.WeaponSlot.encode(message.primary, writer.uint32(/* id 4, wireType 2 =*/34).fork(), q + 1).ldelim();
            if (message.secondary != null && Object.hasOwnProperty.call(message, "secondary"))
                $root.coopgame.WeaponSlot.encode(message.secondary, writer.uint32(/* id 5, wireType 2 =*/42).fork(), q + 1).ldelim();
            if (message.stats != null && Object.hasOwnProperty.call(message, "stats"))
                $root.coopgame.StatBlock.encode(message.stats, writer.uint32(/* id 6, wireType 2 =*/50).fork(), q + 1).ldelim();
            if (message.sprite != null && Object.hasOwnProperty.call(message, "sprite"))
                $root.coopgame.SpriteConfig.encode(message.sprite, writer.uint32(/* id 7, wireType 2 =*/58).fork(), q + 1).ldelim();
            return writer;
        };

        /**
         * Encodes the specified CharacterConfig message, length delimited. Does not implicitly {@link coopgame.CharacterConfig.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.CharacterConfig
         * @static
         * @param {coopgame.ICharacterConfig} message CharacterConfig message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        CharacterConfig.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a CharacterConfig message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.CharacterConfig
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.CharacterConfig} CharacterConfig
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        CharacterConfig.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.CharacterConfig();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.configSeed = reader.uint32();
                        break;
                    }
                case 2: {
                        message.archetype = reader.string();
                        break;
                    }
                case 3: {
                        message.race = reader.string();
                        break;
                    }
                case 4: {
                        message.primary = $root.coopgame.WeaponSlot.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 5: {
                        message.secondary = $root.coopgame.WeaponSlot.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 6: {
                        message.stats = $root.coopgame.StatBlock.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 7: {
                        message.sprite = $root.coopgame.SpriteConfig.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a CharacterConfig message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.CharacterConfig
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.CharacterConfig} CharacterConfig
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        CharacterConfig.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a CharacterConfig message.
         * @function verify
         * @memberof coopgame.CharacterConfig
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        CharacterConfig.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.configSeed != null && Object.hasOwnProperty.call(message, "configSeed"))
                if (!$util.isInteger(message.configSeed))
                    return "configSeed: integer expected";
            if (message.archetype != null && Object.hasOwnProperty.call(message, "archetype"))
                if (!$util.isString(message.archetype))
                    return "archetype: string expected";
            if (message.race != null && Object.hasOwnProperty.call(message, "race"))
                if (!$util.isString(message.race))
                    return "race: string expected";
            if (message.primary != null && Object.hasOwnProperty.call(message, "primary")) {
                var error = $root.coopgame.WeaponSlot.verify(message.primary, long + 1);
                if (error)
                    return "primary." + error;
            }
            if (message.secondary != null && Object.hasOwnProperty.call(message, "secondary")) {
                var error = $root.coopgame.WeaponSlot.verify(message.secondary, long + 1);
                if (error)
                    return "secondary." + error;
            }
            if (message.stats != null && Object.hasOwnProperty.call(message, "stats")) {
                var error = $root.coopgame.StatBlock.verify(message.stats, long + 1);
                if (error)
                    return "stats." + error;
            }
            if (message.sprite != null && Object.hasOwnProperty.call(message, "sprite")) {
                var error = $root.coopgame.SpriteConfig.verify(message.sprite, long + 1);
                if (error)
                    return "sprite." + error;
            }
            return null;
        };

        /**
         * Creates a CharacterConfig message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.CharacterConfig
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.CharacterConfig} CharacterConfig
         */
        CharacterConfig.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.CharacterConfig)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.CharacterConfig: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.CharacterConfig();
            if (object.configSeed != null)
                message.configSeed = object.configSeed >>> 0;
            if (object.archetype != null)
                message.archetype = String(object.archetype);
            if (object.race != null)
                message.race = String(object.race);
            if (object.primary != null) {
                if (!$util.isObject(object.primary))
                    throw TypeError(".coopgame.CharacterConfig.primary: object expected");
                message.primary = $root.coopgame.WeaponSlot.fromObject(object.primary, long + 1);
            }
            if (object.secondary != null) {
                if (!$util.isObject(object.secondary))
                    throw TypeError(".coopgame.CharacterConfig.secondary: object expected");
                message.secondary = $root.coopgame.WeaponSlot.fromObject(object.secondary, long + 1);
            }
            if (object.stats != null) {
                if (!$util.isObject(object.stats))
                    throw TypeError(".coopgame.CharacterConfig.stats: object expected");
                message.stats = $root.coopgame.StatBlock.fromObject(object.stats, long + 1);
            }
            if (object.sprite != null) {
                if (!$util.isObject(object.sprite))
                    throw TypeError(".coopgame.CharacterConfig.sprite: object expected");
                message.sprite = $root.coopgame.SpriteConfig.fromObject(object.sprite, long + 1);
            }
            return message;
        };

        /**
         * Creates a plain object from a CharacterConfig message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.CharacterConfig
         * @static
         * @param {coopgame.CharacterConfig} message CharacterConfig
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        CharacterConfig.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.configSeed = 0;
                object.archetype = "";
                object.race = "";
                object.primary = null;
                object.secondary = null;
                object.stats = null;
                object.sprite = null;
            }
            if (message.configSeed != null && Object.hasOwnProperty.call(message, "configSeed"))
                object.configSeed = message.configSeed;
            if (message.archetype != null && Object.hasOwnProperty.call(message, "archetype"))
                object.archetype = message.archetype;
            if (message.race != null && Object.hasOwnProperty.call(message, "race"))
                object.race = message.race;
            if (message.primary != null && Object.hasOwnProperty.call(message, "primary"))
                object.primary = $root.coopgame.WeaponSlot.toObject(message.primary, options, q + 1);
            if (message.secondary != null && Object.hasOwnProperty.call(message, "secondary"))
                object.secondary = $root.coopgame.WeaponSlot.toObject(message.secondary, options, q + 1);
            if (message.stats != null && Object.hasOwnProperty.call(message, "stats"))
                object.stats = $root.coopgame.StatBlock.toObject(message.stats, options, q + 1);
            if (message.sprite != null && Object.hasOwnProperty.call(message, "sprite"))
                object.sprite = $root.coopgame.SpriteConfig.toObject(message.sprite, options, q + 1);
            return object;
        };

        /**
         * Converts this CharacterConfig to JSON.
         * @function toJSON
         * @memberof coopgame.CharacterConfig
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        CharacterConfig.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for CharacterConfig
         * @function getTypeUrl
         * @memberof coopgame.CharacterConfig
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        CharacterConfig.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.CharacterConfig";
        };

        return CharacterConfig;
    })();

    /**
     * EntityKind enum.
     * @name coopgame.EntityKind
     * @enum {number}
     * @property {number} KIND_UNKNOWN=0 KIND_UNKNOWN value
     * @property {number} KIND_PLAYER=1 KIND_PLAYER value
     * @property {number} KIND_PROP=2 KIND_PROP value
     * @property {number} KIND_PROJECTILE=3 KIND_PROJECTILE value
     * @property {number} KIND_ENEMY=4 KIND_ENEMY value
     * @property {number} KIND_PARTICLE=5 KIND_PARTICLE value
     */
    coopgame.EntityKind = (function() {
        var valuesById = {}, values = Object.create(valuesById);
        values[valuesById[0] = "KIND_UNKNOWN"] = 0;
        values[valuesById[1] = "KIND_PLAYER"] = 1;
        values[valuesById[2] = "KIND_PROP"] = 2;
        values[valuesById[3] = "KIND_PROJECTILE"] = 3;
        values[valuesById[4] = "KIND_ENEMY"] = 4;
        values[valuesById[5] = "KIND_PARTICLE"] = 5;
        return values;
    })();

    /**
     * EntityStateCode enum.
     * @name coopgame.EntityStateCode
     * @enum {number}
     * @property {number} STATE_ALIVE=0 STATE_ALIVE value
     * @property {number} STATE_VAULT=1 STATE_VAULT value
     * @property {number} STATE_DOWNED=2 STATE_DOWNED value
     * @property {number} STATE_CORPSE=3 STATE_CORPSE value
     */
    coopgame.EntityStateCode = (function() {
        var valuesById = {}, values = Object.create(valuesById);
        values[valuesById[0] = "STATE_ALIVE"] = 0;
        values[valuesById[1] = "STATE_VAULT"] = 1;
        values[valuesById[2] = "STATE_DOWNED"] = 2;
        values[valuesById[3] = "STATE_CORPSE"] = 3;
        return values;
    })();

    coopgame.EntityState = (function() {

        /**
         * Properties of an EntityState.
         * @memberof coopgame
         * @interface IEntityState
         * @property {number|null} [entityId] EntityState entityId
         * @property {coopgame.EntityKind|null} [kind] EntityState kind
         * @property {coopgame.IVec2|null} [pos] EntityState pos
         * @property {coopgame.IVec2|null} [vel] EntityState vel
         * @property {coopgame.EntityStateCode|null} [state] EntityState state
         * @property {number|null} [facing] EntityState facing
         * @property {number|null} [health] EntityState health
         * @property {number|null} [playerId] EntityState playerId
         * @property {number|null} [lastInputSeq] EntityState lastInputSeq
         * @property {boolean|null} [crouch] EntityState crouch
         * @property {number|null} [projectileType] EntityState projectileType
         * @property {string|null} [raceId] EntityState raceId
         * @property {string|null} [roleId] EntityState roleId
         * @property {boolean|null} [corpseFading] EntityState corpseFading
         * @property {boolean|null} [corpseFalling] EntityState corpseFalling
         * @property {number|null} [particleType] EntityState particleType
         * @property {number|null} [primaryMag] EntityState primaryMag
         * @property {number|null} [primaryMagReload] EntityState primaryMagReload
         * @property {number|null} [secondaryMag] EntityState secondaryMag
         * @property {number|null} [secondaryMagReload] EntityState secondaryMagReload
         * @property {number|null} [maxHealth] EntityState maxHealth
         */

        /**
         * Constructs a new EntityState.
         * @memberof coopgame
         * @classdesc Represents an EntityState.
         * @implements IEntityState
         * @constructor
         * @param {coopgame.IEntityState=} [properties] Properties to set
         */
        function EntityState(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * EntityState entityId.
         * @member {number} entityId
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.entityId = 0;

        /**
         * EntityState kind.
         * @member {coopgame.EntityKind} kind
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.kind = 0;

        /**
         * EntityState pos.
         * @member {coopgame.IVec2|null|undefined} pos
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.pos = null;

        /**
         * EntityState vel.
         * @member {coopgame.IVec2|null|undefined} vel
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.vel = null;

        /**
         * EntityState state.
         * @member {coopgame.EntityStateCode} state
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.state = 0;

        /**
         * EntityState facing.
         * @member {number} facing
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.facing = 0;

        /**
         * EntityState health.
         * @member {number} health
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.health = 0;

        /**
         * EntityState playerId.
         * @member {number} playerId
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.playerId = 0;

        /**
         * EntityState lastInputSeq.
         * @member {number} lastInputSeq
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.lastInputSeq = 0;

        /**
         * EntityState crouch.
         * @member {boolean} crouch
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.crouch = false;

        /**
         * EntityState projectileType.
         * @member {number} projectileType
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.projectileType = 0;

        /**
         * EntityState raceId.
         * @member {string} raceId
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.raceId = "";

        /**
         * EntityState roleId.
         * @member {string} roleId
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.roleId = "";

        /**
         * EntityState corpseFading.
         * @member {boolean} corpseFading
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.corpseFading = false;

        /**
         * EntityState corpseFalling.
         * @member {boolean} corpseFalling
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.corpseFalling = false;

        /**
         * EntityState particleType.
         * @member {number} particleType
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.particleType = 0;

        /**
         * EntityState primaryMag.
         * @member {number} primaryMag
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.primaryMag = 0;

        /**
         * EntityState primaryMagReload.
         * @member {number} primaryMagReload
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.primaryMagReload = 0;

        /**
         * EntityState secondaryMag.
         * @member {number} secondaryMag
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.secondaryMag = 0;

        /**
         * EntityState secondaryMagReload.
         * @member {number} secondaryMagReload
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.secondaryMagReload = 0;

        /**
         * EntityState maxHealth.
         * @member {number} maxHealth
         * @memberof coopgame.EntityState
         * @instance
         */
        EntityState.prototype.maxHealth = 0;

        /**
         * Creates a new EntityState instance using the specified properties.
         * @function create
         * @memberof coopgame.EntityState
         * @static
         * @param {coopgame.IEntityState=} [properties] Properties to set
         * @returns {coopgame.EntityState} EntityState instance
         */
        EntityState.create = function create(properties) {
            return new EntityState(properties);
        };

        /**
         * Encodes the specified EntityState message. Does not implicitly {@link coopgame.EntityState.verify|verify} messages.
         * @function encode
         * @memberof coopgame.EntityState
         * @static
         * @param {coopgame.IEntityState} message EntityState message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        EntityState.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.entityId != null && Object.hasOwnProperty.call(message, "entityId"))
                writer.uint32(/* id 1, wireType 0 =*/8).uint32(message.entityId);
            if (message.kind != null && Object.hasOwnProperty.call(message, "kind"))
                writer.uint32(/* id 2, wireType 0 =*/16).int32(message.kind);
            if (message.pos != null && Object.hasOwnProperty.call(message, "pos"))
                $root.coopgame.Vec2.encode(message.pos, writer.uint32(/* id 3, wireType 2 =*/26).fork(), q + 1).ldelim();
            if (message.vel != null && Object.hasOwnProperty.call(message, "vel"))
                $root.coopgame.Vec2.encode(message.vel, writer.uint32(/* id 4, wireType 2 =*/34).fork(), q + 1).ldelim();
            if (message.state != null && Object.hasOwnProperty.call(message, "state"))
                writer.uint32(/* id 5, wireType 0 =*/40).int32(message.state);
            if (message.facing != null && Object.hasOwnProperty.call(message, "facing"))
                writer.uint32(/* id 6, wireType 0 =*/48).sint32(message.facing);
            if (message.health != null && Object.hasOwnProperty.call(message, "health"))
                writer.uint32(/* id 7, wireType 0 =*/56).sint32(message.health);
            if (message.playerId != null && Object.hasOwnProperty.call(message, "playerId"))
                writer.uint32(/* id 8, wireType 0 =*/64).uint32(message.playerId);
            if (message.lastInputSeq != null && Object.hasOwnProperty.call(message, "lastInputSeq"))
                writer.uint32(/* id 9, wireType 0 =*/72).uint32(message.lastInputSeq);
            if (message.crouch != null && Object.hasOwnProperty.call(message, "crouch"))
                writer.uint32(/* id 10, wireType 0 =*/80).bool(message.crouch);
            if (message.projectileType != null && Object.hasOwnProperty.call(message, "projectileType"))
                writer.uint32(/* id 11, wireType 0 =*/88).uint32(message.projectileType);
            if (message.raceId != null && Object.hasOwnProperty.call(message, "raceId"))
                writer.uint32(/* id 12, wireType 2 =*/98).string(message.raceId);
            if (message.roleId != null && Object.hasOwnProperty.call(message, "roleId"))
                writer.uint32(/* id 13, wireType 2 =*/106).string(message.roleId);
            if (message.corpseFading != null && Object.hasOwnProperty.call(message, "corpseFading"))
                writer.uint32(/* id 14, wireType 0 =*/112).bool(message.corpseFading);
            if (message.corpseFalling != null && Object.hasOwnProperty.call(message, "corpseFalling"))
                writer.uint32(/* id 15, wireType 0 =*/120).bool(message.corpseFalling);
            if (message.particleType != null && Object.hasOwnProperty.call(message, "particleType"))
                writer.uint32(/* id 16, wireType 0 =*/128).uint32(message.particleType);
            if (message.primaryMag != null && Object.hasOwnProperty.call(message, "primaryMag"))
                writer.uint32(/* id 17, wireType 0 =*/136).uint32(message.primaryMag);
            if (message.primaryMagReload != null && Object.hasOwnProperty.call(message, "primaryMagReload"))
                writer.uint32(/* id 18, wireType 0 =*/144).uint32(message.primaryMagReload);
            if (message.secondaryMag != null && Object.hasOwnProperty.call(message, "secondaryMag"))
                writer.uint32(/* id 19, wireType 0 =*/152).uint32(message.secondaryMag);
            if (message.secondaryMagReload != null && Object.hasOwnProperty.call(message, "secondaryMagReload"))
                writer.uint32(/* id 20, wireType 0 =*/160).uint32(message.secondaryMagReload);
            if (message.maxHealth != null && Object.hasOwnProperty.call(message, "maxHealth"))
                writer.uint32(/* id 21, wireType 0 =*/168).sint32(message.maxHealth);
            return writer;
        };

        /**
         * Encodes the specified EntityState message, length delimited. Does not implicitly {@link coopgame.EntityState.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.EntityState
         * @static
         * @param {coopgame.IEntityState} message EntityState message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        EntityState.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes an EntityState message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.EntityState
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.EntityState} EntityState
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        EntityState.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.EntityState();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.entityId = reader.uint32();
                        break;
                    }
                case 2: {
                        message.kind = reader.int32();
                        break;
                    }
                case 3: {
                        message.pos = $root.coopgame.Vec2.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 4: {
                        message.vel = $root.coopgame.Vec2.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 5: {
                        message.state = reader.int32();
                        break;
                    }
                case 6: {
                        message.facing = reader.sint32();
                        break;
                    }
                case 7: {
                        message.health = reader.sint32();
                        break;
                    }
                case 8: {
                        message.playerId = reader.uint32();
                        break;
                    }
                case 9: {
                        message.lastInputSeq = reader.uint32();
                        break;
                    }
                case 10: {
                        message.crouch = reader.bool();
                        break;
                    }
                case 11: {
                        message.projectileType = reader.uint32();
                        break;
                    }
                case 12: {
                        message.raceId = reader.string();
                        break;
                    }
                case 13: {
                        message.roleId = reader.string();
                        break;
                    }
                case 14: {
                        message.corpseFading = reader.bool();
                        break;
                    }
                case 15: {
                        message.corpseFalling = reader.bool();
                        break;
                    }
                case 16: {
                        message.particleType = reader.uint32();
                        break;
                    }
                case 17: {
                        message.primaryMag = reader.uint32();
                        break;
                    }
                case 18: {
                        message.primaryMagReload = reader.uint32();
                        break;
                    }
                case 19: {
                        message.secondaryMag = reader.uint32();
                        break;
                    }
                case 20: {
                        message.secondaryMagReload = reader.uint32();
                        break;
                    }
                case 21: {
                        message.maxHealth = reader.sint32();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes an EntityState message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.EntityState
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.EntityState} EntityState
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        EntityState.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies an EntityState message.
         * @function verify
         * @memberof coopgame.EntityState
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        EntityState.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.entityId != null && Object.hasOwnProperty.call(message, "entityId"))
                if (!$util.isInteger(message.entityId))
                    return "entityId: integer expected";
            if (message.kind != null && Object.hasOwnProperty.call(message, "kind"))
                switch (message.kind) {
                default:
                    return "kind: enum value expected";
                case 0:
                case 1:
                case 2:
                case 3:
                case 4:
                case 5:
                    break;
                }
            if (message.pos != null && Object.hasOwnProperty.call(message, "pos")) {
                var error = $root.coopgame.Vec2.verify(message.pos, long + 1);
                if (error)
                    return "pos." + error;
            }
            if (message.vel != null && Object.hasOwnProperty.call(message, "vel")) {
                var error = $root.coopgame.Vec2.verify(message.vel, long + 1);
                if (error)
                    return "vel." + error;
            }
            if (message.state != null && Object.hasOwnProperty.call(message, "state"))
                switch (message.state) {
                default:
                    return "state: enum value expected";
                case 0:
                case 1:
                case 2:
                case 3:
                    break;
                }
            if (message.facing != null && Object.hasOwnProperty.call(message, "facing"))
                if (!$util.isInteger(message.facing))
                    return "facing: integer expected";
            if (message.health != null && Object.hasOwnProperty.call(message, "health"))
                if (!$util.isInteger(message.health))
                    return "health: integer expected";
            if (message.playerId != null && Object.hasOwnProperty.call(message, "playerId"))
                if (!$util.isInteger(message.playerId))
                    return "playerId: integer expected";
            if (message.lastInputSeq != null && Object.hasOwnProperty.call(message, "lastInputSeq"))
                if (!$util.isInteger(message.lastInputSeq))
                    return "lastInputSeq: integer expected";
            if (message.crouch != null && Object.hasOwnProperty.call(message, "crouch"))
                if (typeof message.crouch !== "boolean")
                    return "crouch: boolean expected";
            if (message.projectileType != null && Object.hasOwnProperty.call(message, "projectileType"))
                if (!$util.isInteger(message.projectileType))
                    return "projectileType: integer expected";
            if (message.raceId != null && Object.hasOwnProperty.call(message, "raceId"))
                if (!$util.isString(message.raceId))
                    return "raceId: string expected";
            if (message.roleId != null && Object.hasOwnProperty.call(message, "roleId"))
                if (!$util.isString(message.roleId))
                    return "roleId: string expected";
            if (message.corpseFading != null && Object.hasOwnProperty.call(message, "corpseFading"))
                if (typeof message.corpseFading !== "boolean")
                    return "corpseFading: boolean expected";
            if (message.corpseFalling != null && Object.hasOwnProperty.call(message, "corpseFalling"))
                if (typeof message.corpseFalling !== "boolean")
                    return "corpseFalling: boolean expected";
            if (message.particleType != null && Object.hasOwnProperty.call(message, "particleType"))
                if (!$util.isInteger(message.particleType))
                    return "particleType: integer expected";
            if (message.primaryMag != null && Object.hasOwnProperty.call(message, "primaryMag"))
                if (!$util.isInteger(message.primaryMag))
                    return "primaryMag: integer expected";
            if (message.primaryMagReload != null && Object.hasOwnProperty.call(message, "primaryMagReload"))
                if (!$util.isInteger(message.primaryMagReload))
                    return "primaryMagReload: integer expected";
            if (message.secondaryMag != null && Object.hasOwnProperty.call(message, "secondaryMag"))
                if (!$util.isInteger(message.secondaryMag))
                    return "secondaryMag: integer expected";
            if (message.secondaryMagReload != null && Object.hasOwnProperty.call(message, "secondaryMagReload"))
                if (!$util.isInteger(message.secondaryMagReload))
                    return "secondaryMagReload: integer expected";
            if (message.maxHealth != null && Object.hasOwnProperty.call(message, "maxHealth"))
                if (!$util.isInteger(message.maxHealth))
                    return "maxHealth: integer expected";
            return null;
        };

        /**
         * Creates an EntityState message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.EntityState
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.EntityState} EntityState
         */
        EntityState.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.EntityState)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.EntityState: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.EntityState();
            if (object.entityId != null)
                message.entityId = object.entityId >>> 0;
            switch (object.kind) {
            default:
                if (typeof object.kind === "number") {
                    message.kind = object.kind;
                    break;
                }
                break;
            case "KIND_UNKNOWN":
            case 0:
                message.kind = 0;
                break;
            case "KIND_PLAYER":
            case 1:
                message.kind = 1;
                break;
            case "KIND_PROP":
            case 2:
                message.kind = 2;
                break;
            case "KIND_PROJECTILE":
            case 3:
                message.kind = 3;
                break;
            case "KIND_ENEMY":
            case 4:
                message.kind = 4;
                break;
            case "KIND_PARTICLE":
            case 5:
                message.kind = 5;
                break;
            }
            if (object.pos != null) {
                if (!$util.isObject(object.pos))
                    throw TypeError(".coopgame.EntityState.pos: object expected");
                message.pos = $root.coopgame.Vec2.fromObject(object.pos, long + 1);
            }
            if (object.vel != null) {
                if (!$util.isObject(object.vel))
                    throw TypeError(".coopgame.EntityState.vel: object expected");
                message.vel = $root.coopgame.Vec2.fromObject(object.vel, long + 1);
            }
            switch (object.state) {
            default:
                if (typeof object.state === "number") {
                    message.state = object.state;
                    break;
                }
                break;
            case "STATE_ALIVE":
            case 0:
                message.state = 0;
                break;
            case "STATE_VAULT":
            case 1:
                message.state = 1;
                break;
            case "STATE_DOWNED":
            case 2:
                message.state = 2;
                break;
            case "STATE_CORPSE":
            case 3:
                message.state = 3;
                break;
            }
            if (object.facing != null)
                message.facing = object.facing | 0;
            if (object.health != null)
                message.health = object.health | 0;
            if (object.playerId != null)
                message.playerId = object.playerId >>> 0;
            if (object.lastInputSeq != null)
                message.lastInputSeq = object.lastInputSeq >>> 0;
            if (object.crouch != null)
                message.crouch = Boolean(object.crouch);
            if (object.projectileType != null)
                message.projectileType = object.projectileType >>> 0;
            if (object.raceId != null)
                message.raceId = String(object.raceId);
            if (object.roleId != null)
                message.roleId = String(object.roleId);
            if (object.corpseFading != null)
                message.corpseFading = Boolean(object.corpseFading);
            if (object.corpseFalling != null)
                message.corpseFalling = Boolean(object.corpseFalling);
            if (object.particleType != null)
                message.particleType = object.particleType >>> 0;
            if (object.primaryMag != null)
                message.primaryMag = object.primaryMag >>> 0;
            if (object.primaryMagReload != null)
                message.primaryMagReload = object.primaryMagReload >>> 0;
            if (object.secondaryMag != null)
                message.secondaryMag = object.secondaryMag >>> 0;
            if (object.secondaryMagReload != null)
                message.secondaryMagReload = object.secondaryMagReload >>> 0;
            if (object.maxHealth != null)
                message.maxHealth = object.maxHealth | 0;
            return message;
        };

        /**
         * Creates a plain object from an EntityState message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.EntityState
         * @static
         * @param {coopgame.EntityState} message EntityState
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        EntityState.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.entityId = 0;
                object.kind = options.enums === String ? "KIND_UNKNOWN" : 0;
                object.pos = null;
                object.vel = null;
                object.state = options.enums === String ? "STATE_ALIVE" : 0;
                object.facing = 0;
                object.health = 0;
                object.playerId = 0;
                object.lastInputSeq = 0;
                object.crouch = false;
                object.projectileType = 0;
                object.raceId = "";
                object.roleId = "";
                object.corpseFading = false;
                object.corpseFalling = false;
                object.particleType = 0;
                object.primaryMag = 0;
                object.primaryMagReload = 0;
                object.secondaryMag = 0;
                object.secondaryMagReload = 0;
                object.maxHealth = 0;
            }
            if (message.entityId != null && Object.hasOwnProperty.call(message, "entityId"))
                object.entityId = message.entityId;
            if (message.kind != null && Object.hasOwnProperty.call(message, "kind"))
                object.kind = options.enums === String ? $root.coopgame.EntityKind[message.kind] === undefined ? message.kind : $root.coopgame.EntityKind[message.kind] : message.kind;
            if (message.pos != null && Object.hasOwnProperty.call(message, "pos"))
                object.pos = $root.coopgame.Vec2.toObject(message.pos, options, q + 1);
            if (message.vel != null && Object.hasOwnProperty.call(message, "vel"))
                object.vel = $root.coopgame.Vec2.toObject(message.vel, options, q + 1);
            if (message.state != null && Object.hasOwnProperty.call(message, "state"))
                object.state = options.enums === String ? $root.coopgame.EntityStateCode[message.state] === undefined ? message.state : $root.coopgame.EntityStateCode[message.state] : message.state;
            if (message.facing != null && Object.hasOwnProperty.call(message, "facing"))
                object.facing = message.facing;
            if (message.health != null && Object.hasOwnProperty.call(message, "health"))
                object.health = message.health;
            if (message.playerId != null && Object.hasOwnProperty.call(message, "playerId"))
                object.playerId = message.playerId;
            if (message.lastInputSeq != null && Object.hasOwnProperty.call(message, "lastInputSeq"))
                object.lastInputSeq = message.lastInputSeq;
            if (message.crouch != null && Object.hasOwnProperty.call(message, "crouch"))
                object.crouch = message.crouch;
            if (message.projectileType != null && Object.hasOwnProperty.call(message, "projectileType"))
                object.projectileType = message.projectileType;
            if (message.raceId != null && Object.hasOwnProperty.call(message, "raceId"))
                object.raceId = message.raceId;
            if (message.roleId != null && Object.hasOwnProperty.call(message, "roleId"))
                object.roleId = message.roleId;
            if (message.corpseFading != null && Object.hasOwnProperty.call(message, "corpseFading"))
                object.corpseFading = message.corpseFading;
            if (message.corpseFalling != null && Object.hasOwnProperty.call(message, "corpseFalling"))
                object.corpseFalling = message.corpseFalling;
            if (message.particleType != null && Object.hasOwnProperty.call(message, "particleType"))
                object.particleType = message.particleType;
            if (message.primaryMag != null && Object.hasOwnProperty.call(message, "primaryMag"))
                object.primaryMag = message.primaryMag;
            if (message.primaryMagReload != null && Object.hasOwnProperty.call(message, "primaryMagReload"))
                object.primaryMagReload = message.primaryMagReload;
            if (message.secondaryMag != null && Object.hasOwnProperty.call(message, "secondaryMag"))
                object.secondaryMag = message.secondaryMag;
            if (message.secondaryMagReload != null && Object.hasOwnProperty.call(message, "secondaryMagReload"))
                object.secondaryMagReload = message.secondaryMagReload;
            if (message.maxHealth != null && Object.hasOwnProperty.call(message, "maxHealth"))
                object.maxHealth = message.maxHealth;
            return object;
        };

        /**
         * Converts this EntityState to JSON.
         * @function toJSON
         * @memberof coopgame.EntityState
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        EntityState.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for EntityState
         * @function getTypeUrl
         * @memberof coopgame.EntityState
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        EntityState.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.EntityState";
        };

        return EntityState;
    })();

    coopgame.Snapshot = (function() {

        /**
         * Properties of a Snapshot.
         * @memberof coopgame
         * @interface ISnapshot
         * @property {number|Long|null} [tick] Snapshot tick
         * @property {number|null} [seed] Snapshot seed
         * @property {Array.<coopgame.IEntityState>|null} [entities] Snapshot entities
         */

        /**
         * Constructs a new Snapshot.
         * @memberof coopgame
         * @classdesc Represents a Snapshot.
         * @implements ISnapshot
         * @constructor
         * @param {coopgame.ISnapshot=} [properties] Properties to set
         */
        function Snapshot(properties) {
            this.entities = [];
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * Snapshot tick.
         * @member {number|Long} tick
         * @memberof coopgame.Snapshot
         * @instance
         */
        Snapshot.prototype.tick = $util.Long ? $util.Long.fromBits(0,0,true) : 0;

        /**
         * Snapshot seed.
         * @member {number} seed
         * @memberof coopgame.Snapshot
         * @instance
         */
        Snapshot.prototype.seed = 0;

        /**
         * Snapshot entities.
         * @member {Array.<coopgame.IEntityState>} entities
         * @memberof coopgame.Snapshot
         * @instance
         */
        Snapshot.prototype.entities = $util.emptyArray;

        /**
         * Creates a new Snapshot instance using the specified properties.
         * @function create
         * @memberof coopgame.Snapshot
         * @static
         * @param {coopgame.ISnapshot=} [properties] Properties to set
         * @returns {coopgame.Snapshot} Snapshot instance
         */
        Snapshot.create = function create(properties) {
            return new Snapshot(properties);
        };

        /**
         * Encodes the specified Snapshot message. Does not implicitly {@link coopgame.Snapshot.verify|verify} messages.
         * @function encode
         * @memberof coopgame.Snapshot
         * @static
         * @param {coopgame.ISnapshot} message Snapshot message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        Snapshot.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                writer.uint32(/* id 1, wireType 0 =*/8).uint64(message.tick);
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                writer.uint32(/* id 2, wireType 0 =*/16).uint32(message.seed);
            if (message.entities != null && message.entities.length)
                for (var i = 0; i < message.entities.length; ++i)
                    $root.coopgame.EntityState.encode(message.entities[i], writer.uint32(/* id 3, wireType 2 =*/26).fork(), q + 1).ldelim();
            return writer;
        };

        /**
         * Encodes the specified Snapshot message, length delimited. Does not implicitly {@link coopgame.Snapshot.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.Snapshot
         * @static
         * @param {coopgame.ISnapshot} message Snapshot message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        Snapshot.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a Snapshot message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.Snapshot
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.Snapshot} Snapshot
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        Snapshot.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.Snapshot();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.tick = reader.uint64();
                        break;
                    }
                case 2: {
                        message.seed = reader.uint32();
                        break;
                    }
                case 3: {
                        if (!(message.entities && message.entities.length))
                            message.entities = [];
                        message.entities.push($root.coopgame.EntityState.decode(reader, reader.uint32(), undefined, long + 1));
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a Snapshot message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.Snapshot
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.Snapshot} Snapshot
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        Snapshot.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a Snapshot message.
         * @function verify
         * @memberof coopgame.Snapshot
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        Snapshot.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (!$util.isInteger(message.tick) && !(message.tick && $util.isInteger(message.tick.low) && $util.isInteger(message.tick.high)))
                    return "tick: integer|Long expected";
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                if (!$util.isInteger(message.seed))
                    return "seed: integer expected";
            if (message.entities != null && Object.hasOwnProperty.call(message, "entities")) {
                if (!Array.isArray(message.entities))
                    return "entities: array expected";
                for (var i = 0; i < message.entities.length; ++i) {
                    var error = $root.coopgame.EntityState.verify(message.entities[i], long + 1);
                    if (error)
                        return "entities." + error;
                }
            }
            return null;
        };

        /**
         * Creates a Snapshot message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.Snapshot
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.Snapshot} Snapshot
         */
        Snapshot.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.Snapshot)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.Snapshot: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.Snapshot();
            if (object.tick != null)
                if ($util.Long)
                    message.tick = $util.Long.fromValue(object.tick, true);
                else if (typeof object.tick === "string")
                    message.tick = parseInt(object.tick, 10);
                else if (typeof object.tick === "number")
                    message.tick = object.tick;
                else if (typeof object.tick === "object")
                    message.tick = new $util.LongBits(object.tick.low >>> 0, object.tick.high >>> 0).toNumber(true);
            if (object.seed != null)
                message.seed = object.seed >>> 0;
            if (object.entities) {
                if (!Array.isArray(object.entities))
                    throw TypeError(".coopgame.Snapshot.entities: array expected");
                message.entities = [];
                for (var i = 0; i < object.entities.length; ++i) {
                    if (!$util.isObject(object.entities[i]))
                        throw TypeError(".coopgame.Snapshot.entities: object expected");
                    message.entities[i] = $root.coopgame.EntityState.fromObject(object.entities[i], long + 1);
                }
            }
            return message;
        };

        /**
         * Creates a plain object from a Snapshot message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.Snapshot
         * @static
         * @param {coopgame.Snapshot} message Snapshot
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        Snapshot.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.arrays || options.defaults)
                object.entities = [];
            if (options.defaults) {
                if ($util.Long) {
                    var long = new $util.Long(0, 0, true);
                    object.tick = options.longs === String ? long.toString() : options.longs === Number ? long.toNumber() : typeof BigInt !== "undefined" && options.longs === BigInt ? long.toBigInt() : long;
                } else
                    object.tick = options.longs === String ? "0" : typeof BigInt !== "undefined" && options.longs === BigInt ? BigInt("0") : 0;
                object.seed = 0;
            }
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (typeof BigInt !== "undefined" && options.longs === BigInt)
                    object.tick = typeof message.tick === "number" ? BigInt(message.tick) : $util.Long.fromBits(message.tick.low >>> 0, message.tick.high >>> 0, true).toBigInt();
                else if (typeof message.tick === "number")
                    object.tick = options.longs === String ? String(message.tick) : message.tick;
                else
                    object.tick = options.longs === String ? $util.Long.prototype.toString.call(message.tick) : options.longs === Number ? new $util.LongBits(message.tick.low >>> 0, message.tick.high >>> 0).toNumber(true) : message.tick;
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                object.seed = message.seed;
            if (message.entities && message.entities.length) {
                object.entities = [];
                for (var j = 0; j < message.entities.length; ++j)
                    object.entities[j] = $root.coopgame.EntityState.toObject(message.entities[j], options, q + 1);
            }
            return object;
        };

        /**
         * Converts this Snapshot to JSON.
         * @function toJSON
         * @memberof coopgame.Snapshot
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        Snapshot.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for Snapshot
         * @function getTypeUrl
         * @memberof coopgame.Snapshot
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        Snapshot.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.Snapshot";
        };

        return Snapshot;
    })();

    coopgame.SnapshotUpdate = (function() {

        /**
         * Properties of a SnapshotUpdate.
         * @memberof coopgame
         * @interface ISnapshotUpdate
         * @property {number|Long|null} [tick] SnapshotUpdate tick
         * @property {Array.<coopgame.IEntityState>|null} [entities] SnapshotUpdate entities
         * @property {Array.<number>|null} [removed] SnapshotUpdate removed
         */

        /**
         * Constructs a new SnapshotUpdate.
         * @memberof coopgame
         * @classdesc Represents a SnapshotUpdate.
         * @implements ISnapshotUpdate
         * @constructor
         * @param {coopgame.ISnapshotUpdate=} [properties] Properties to set
         */
        function SnapshotUpdate(properties) {
            this.entities = [];
            this.removed = [];
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * SnapshotUpdate tick.
         * @member {number|Long} tick
         * @memberof coopgame.SnapshotUpdate
         * @instance
         */
        SnapshotUpdate.prototype.tick = $util.Long ? $util.Long.fromBits(0,0,true) : 0;

        /**
         * SnapshotUpdate entities.
         * @member {Array.<coopgame.IEntityState>} entities
         * @memberof coopgame.SnapshotUpdate
         * @instance
         */
        SnapshotUpdate.prototype.entities = $util.emptyArray;

        /**
         * SnapshotUpdate removed.
         * @member {Array.<number>} removed
         * @memberof coopgame.SnapshotUpdate
         * @instance
         */
        SnapshotUpdate.prototype.removed = $util.emptyArray;

        /**
         * Creates a new SnapshotUpdate instance using the specified properties.
         * @function create
         * @memberof coopgame.SnapshotUpdate
         * @static
         * @param {coopgame.ISnapshotUpdate=} [properties] Properties to set
         * @returns {coopgame.SnapshotUpdate} SnapshotUpdate instance
         */
        SnapshotUpdate.create = function create(properties) {
            return new SnapshotUpdate(properties);
        };

        /**
         * Encodes the specified SnapshotUpdate message. Does not implicitly {@link coopgame.SnapshotUpdate.verify|verify} messages.
         * @function encode
         * @memberof coopgame.SnapshotUpdate
         * @static
         * @param {coopgame.ISnapshotUpdate} message SnapshotUpdate message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        SnapshotUpdate.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                writer.uint32(/* id 1, wireType 0 =*/8).uint64(message.tick);
            if (message.entities != null && message.entities.length)
                for (var i = 0; i < message.entities.length; ++i)
                    $root.coopgame.EntityState.encode(message.entities[i], writer.uint32(/* id 2, wireType 2 =*/18).fork(), q + 1).ldelim();
            if (message.removed != null && message.removed.length) {
                writer.uint32(/* id 3, wireType 2 =*/26).fork();
                for (var i = 0; i < message.removed.length; ++i)
                    writer.uint32(message.removed[i]);
                writer.ldelim();
            }
            return writer;
        };

        /**
         * Encodes the specified SnapshotUpdate message, length delimited. Does not implicitly {@link coopgame.SnapshotUpdate.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.SnapshotUpdate
         * @static
         * @param {coopgame.ISnapshotUpdate} message SnapshotUpdate message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        SnapshotUpdate.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a SnapshotUpdate message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.SnapshotUpdate
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.SnapshotUpdate} SnapshotUpdate
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        SnapshotUpdate.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.SnapshotUpdate();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.tick = reader.uint64();
                        break;
                    }
                case 2: {
                        if (!(message.entities && message.entities.length))
                            message.entities = [];
                        message.entities.push($root.coopgame.EntityState.decode(reader, reader.uint32(), undefined, long + 1));
                        break;
                    }
                case 3: {
                        if (!(message.removed && message.removed.length))
                            message.removed = [];
                        if ((tag & 7) === 2) {
                            var end2 = reader.uint32() + reader.pos;
                            if (end2 > reader.len)
                                throw RangeError("index out of range");
                            reader.len = end2;
                            while (reader.pos < end2)
                                message.removed.push(reader.uint32());
                            if (reader.pos !== end2)
                                throw RangeError("index out of range");
                            reader.len = end;
                        } else
                            message.removed.push(reader.uint32());
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a SnapshotUpdate message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.SnapshotUpdate
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.SnapshotUpdate} SnapshotUpdate
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        SnapshotUpdate.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a SnapshotUpdate message.
         * @function verify
         * @memberof coopgame.SnapshotUpdate
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        SnapshotUpdate.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (!$util.isInteger(message.tick) && !(message.tick && $util.isInteger(message.tick.low) && $util.isInteger(message.tick.high)))
                    return "tick: integer|Long expected";
            if (message.entities != null && Object.hasOwnProperty.call(message, "entities")) {
                if (!Array.isArray(message.entities))
                    return "entities: array expected";
                for (var i = 0; i < message.entities.length; ++i) {
                    var error = $root.coopgame.EntityState.verify(message.entities[i], long + 1);
                    if (error)
                        return "entities." + error;
                }
            }
            if (message.removed != null && Object.hasOwnProperty.call(message, "removed")) {
                if (!Array.isArray(message.removed))
                    return "removed: array expected";
                for (var i = 0; i < message.removed.length; ++i)
                    if (!$util.isInteger(message.removed[i]))
                        return "removed: integer[] expected";
            }
            return null;
        };

        /**
         * Creates a SnapshotUpdate message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.SnapshotUpdate
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.SnapshotUpdate} SnapshotUpdate
         */
        SnapshotUpdate.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.SnapshotUpdate)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.SnapshotUpdate: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.SnapshotUpdate();
            if (object.tick != null)
                if ($util.Long)
                    message.tick = $util.Long.fromValue(object.tick, true);
                else if (typeof object.tick === "string")
                    message.tick = parseInt(object.tick, 10);
                else if (typeof object.tick === "number")
                    message.tick = object.tick;
                else if (typeof object.tick === "object")
                    message.tick = new $util.LongBits(object.tick.low >>> 0, object.tick.high >>> 0).toNumber(true);
            if (object.entities) {
                if (!Array.isArray(object.entities))
                    throw TypeError(".coopgame.SnapshotUpdate.entities: array expected");
                message.entities = [];
                for (var i = 0; i < object.entities.length; ++i) {
                    if (!$util.isObject(object.entities[i]))
                        throw TypeError(".coopgame.SnapshotUpdate.entities: object expected");
                    message.entities[i] = $root.coopgame.EntityState.fromObject(object.entities[i], long + 1);
                }
            }
            if (object.removed) {
                if (!Array.isArray(object.removed))
                    throw TypeError(".coopgame.SnapshotUpdate.removed: array expected");
                message.removed = [];
                for (var i = 0; i < object.removed.length; ++i)
                    message.removed[i] = object.removed[i] >>> 0;
            }
            return message;
        };

        /**
         * Creates a plain object from a SnapshotUpdate message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.SnapshotUpdate
         * @static
         * @param {coopgame.SnapshotUpdate} message SnapshotUpdate
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        SnapshotUpdate.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.arrays || options.defaults) {
                object.entities = [];
                object.removed = [];
            }
            if (options.defaults)
                if ($util.Long) {
                    var long = new $util.Long(0, 0, true);
                    object.tick = options.longs === String ? long.toString() : options.longs === Number ? long.toNumber() : typeof BigInt !== "undefined" && options.longs === BigInt ? long.toBigInt() : long;
                } else
                    object.tick = options.longs === String ? "0" : typeof BigInt !== "undefined" && options.longs === BigInt ? BigInt("0") : 0;
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (typeof BigInt !== "undefined" && options.longs === BigInt)
                    object.tick = typeof message.tick === "number" ? BigInt(message.tick) : $util.Long.fromBits(message.tick.low >>> 0, message.tick.high >>> 0, true).toBigInt();
                else if (typeof message.tick === "number")
                    object.tick = options.longs === String ? String(message.tick) : message.tick;
                else
                    object.tick = options.longs === String ? $util.Long.prototype.toString.call(message.tick) : options.longs === Number ? new $util.LongBits(message.tick.low >>> 0, message.tick.high >>> 0).toNumber(true) : message.tick;
            if (message.entities && message.entities.length) {
                object.entities = [];
                for (var j = 0; j < message.entities.length; ++j)
                    object.entities[j] = $root.coopgame.EntityState.toObject(message.entities[j], options, q + 1);
            }
            if (message.removed && message.removed.length) {
                object.removed = [];
                for (var j = 0; j < message.removed.length; ++j)
                    object.removed[j] = message.removed[j];
            }
            return object;
        };

        /**
         * Converts this SnapshotUpdate to JSON.
         * @function toJSON
         * @memberof coopgame.SnapshotUpdate
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        SnapshotUpdate.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for SnapshotUpdate
         * @function getTypeUrl
         * @memberof coopgame.SnapshotUpdate
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        SnapshotUpdate.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.SnapshotUpdate";
        };

        return SnapshotUpdate;
    })();

    coopgame.Platform = (function() {

        /**
         * Properties of a Platform.
         * @memberof coopgame
         * @interface IPlatform
         * @property {number|null} [x] Platform x
         * @property {number|null} [y] Platform y
         * @property {number|null} [width] Platform width
         * @property {number|null} [height] Platform height
         * @property {boolean|null} [oneWay] Platform oneWay
         */

        /**
         * Constructs a new Platform.
         * @memberof coopgame
         * @classdesc Represents a Platform.
         * @implements IPlatform
         * @constructor
         * @param {coopgame.IPlatform=} [properties] Properties to set
         */
        function Platform(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * Platform x.
         * @member {number} x
         * @memberof coopgame.Platform
         * @instance
         */
        Platform.prototype.x = 0;

        /**
         * Platform y.
         * @member {number} y
         * @memberof coopgame.Platform
         * @instance
         */
        Platform.prototype.y = 0;

        /**
         * Platform width.
         * @member {number} width
         * @memberof coopgame.Platform
         * @instance
         */
        Platform.prototype.width = 0;

        /**
         * Platform height.
         * @member {number} height
         * @memberof coopgame.Platform
         * @instance
         */
        Platform.prototype.height = 0;

        /**
         * Platform oneWay.
         * @member {boolean} oneWay
         * @memberof coopgame.Platform
         * @instance
         */
        Platform.prototype.oneWay = false;

        /**
         * Creates a new Platform instance using the specified properties.
         * @function create
         * @memberof coopgame.Platform
         * @static
         * @param {coopgame.IPlatform=} [properties] Properties to set
         * @returns {coopgame.Platform} Platform instance
         */
        Platform.create = function create(properties) {
            return new Platform(properties);
        };

        /**
         * Encodes the specified Platform message. Does not implicitly {@link coopgame.Platform.verify|verify} messages.
         * @function encode
         * @memberof coopgame.Platform
         * @static
         * @param {coopgame.IPlatform} message Platform message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        Platform.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.x != null && Object.hasOwnProperty.call(message, "x"))
                writer.uint32(/* id 1, wireType 0 =*/8).sint32(message.x);
            if (message.y != null && Object.hasOwnProperty.call(message, "y"))
                writer.uint32(/* id 2, wireType 0 =*/16).sint32(message.y);
            if (message.width != null && Object.hasOwnProperty.call(message, "width"))
                writer.uint32(/* id 3, wireType 0 =*/24).sint32(message.width);
            if (message.height != null && Object.hasOwnProperty.call(message, "height"))
                writer.uint32(/* id 4, wireType 0 =*/32).sint32(message.height);
            if (message.oneWay != null && Object.hasOwnProperty.call(message, "oneWay"))
                writer.uint32(/* id 5, wireType 0 =*/40).bool(message.oneWay);
            return writer;
        };

        /**
         * Encodes the specified Platform message, length delimited. Does not implicitly {@link coopgame.Platform.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.Platform
         * @static
         * @param {coopgame.IPlatform} message Platform message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        Platform.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a Platform message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.Platform
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.Platform} Platform
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        Platform.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.Platform();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.x = reader.sint32();
                        break;
                    }
                case 2: {
                        message.y = reader.sint32();
                        break;
                    }
                case 3: {
                        message.width = reader.sint32();
                        break;
                    }
                case 4: {
                        message.height = reader.sint32();
                        break;
                    }
                case 5: {
                        message.oneWay = reader.bool();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a Platform message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.Platform
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.Platform} Platform
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        Platform.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a Platform message.
         * @function verify
         * @memberof coopgame.Platform
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        Platform.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.x != null && Object.hasOwnProperty.call(message, "x"))
                if (!$util.isInteger(message.x))
                    return "x: integer expected";
            if (message.y != null && Object.hasOwnProperty.call(message, "y"))
                if (!$util.isInteger(message.y))
                    return "y: integer expected";
            if (message.width != null && Object.hasOwnProperty.call(message, "width"))
                if (!$util.isInteger(message.width))
                    return "width: integer expected";
            if (message.height != null && Object.hasOwnProperty.call(message, "height"))
                if (!$util.isInteger(message.height))
                    return "height: integer expected";
            if (message.oneWay != null && Object.hasOwnProperty.call(message, "oneWay"))
                if (typeof message.oneWay !== "boolean")
                    return "oneWay: boolean expected";
            return null;
        };

        /**
         * Creates a Platform message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.Platform
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.Platform} Platform
         */
        Platform.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.Platform)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.Platform: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.Platform();
            if (object.x != null)
                message.x = object.x | 0;
            if (object.y != null)
                message.y = object.y | 0;
            if (object.width != null)
                message.width = object.width | 0;
            if (object.height != null)
                message.height = object.height | 0;
            if (object.oneWay != null)
                message.oneWay = Boolean(object.oneWay);
            return message;
        };

        /**
         * Creates a plain object from a Platform message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.Platform
         * @static
         * @param {coopgame.Platform} message Platform
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        Platform.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.x = 0;
                object.y = 0;
                object.width = 0;
                object.height = 0;
                object.oneWay = false;
            }
            if (message.x != null && Object.hasOwnProperty.call(message, "x"))
                object.x = message.x;
            if (message.y != null && Object.hasOwnProperty.call(message, "y"))
                object.y = message.y;
            if (message.width != null && Object.hasOwnProperty.call(message, "width"))
                object.width = message.width;
            if (message.height != null && Object.hasOwnProperty.call(message, "height"))
                object.height = message.height;
            if (message.oneWay != null && Object.hasOwnProperty.call(message, "oneWay"))
                object.oneWay = message.oneWay;
            return object;
        };

        /**
         * Converts this Platform to JSON.
         * @function toJSON
         * @memberof coopgame.Platform
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        Platform.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for Platform
         * @function getTypeUrl
         * @memberof coopgame.Platform
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        Platform.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.Platform";
        };

        return Platform;
    })();

    coopgame.WorldInfo = (function() {

        /**
         * Properties of a WorldInfo.
         * @memberof coopgame
         * @interface IWorldInfo
         * @property {number|null} [seed] WorldInfo seed
         * @property {number|null} [minX] WorldInfo minX
         * @property {number|null} [maxX] WorldInfo maxX
         * @property {number|null} [groundY] WorldInfo groundY
         * @property {Array.<coopgame.IPlatform>|null} [platforms] WorldInfo platforms
         * @property {number|null} [layoutHash] WorldInfo layoutHash
         * @property {number|null} [tilePx] WorldInfo tilePx
         * @property {number|null} [sectionTiles] WorldInfo sectionTiles
         * @property {number|null} [worldHeightTiles] WorldInfo worldHeightTiles
         * @property {number|null} [firstSection] WorldInfo firstSection
         * @property {number|null} [lastSection] WorldInfo lastSection
         */

        /**
         * Constructs a new WorldInfo.
         * @memberof coopgame
         * @classdesc Represents a WorldInfo.
         * @implements IWorldInfo
         * @constructor
         * @param {coopgame.IWorldInfo=} [properties] Properties to set
         */
        function WorldInfo(properties) {
            this.platforms = [];
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * WorldInfo seed.
         * @member {number} seed
         * @memberof coopgame.WorldInfo
         * @instance
         */
        WorldInfo.prototype.seed = 0;

        /**
         * WorldInfo minX.
         * @member {number} minX
         * @memberof coopgame.WorldInfo
         * @instance
         */
        WorldInfo.prototype.minX = 0;

        /**
         * WorldInfo maxX.
         * @member {number} maxX
         * @memberof coopgame.WorldInfo
         * @instance
         */
        WorldInfo.prototype.maxX = 0;

        /**
         * WorldInfo groundY.
         * @member {number} groundY
         * @memberof coopgame.WorldInfo
         * @instance
         */
        WorldInfo.prototype.groundY = 0;

        /**
         * WorldInfo platforms.
         * @member {Array.<coopgame.IPlatform>} platforms
         * @memberof coopgame.WorldInfo
         * @instance
         */
        WorldInfo.prototype.platforms = $util.emptyArray;

        /**
         * WorldInfo layoutHash.
         * @member {number} layoutHash
         * @memberof coopgame.WorldInfo
         * @instance
         */
        WorldInfo.prototype.layoutHash = 0;

        /**
         * WorldInfo tilePx.
         * @member {number} tilePx
         * @memberof coopgame.WorldInfo
         * @instance
         */
        WorldInfo.prototype.tilePx = 0;

        /**
         * WorldInfo sectionTiles.
         * @member {number} sectionTiles
         * @memberof coopgame.WorldInfo
         * @instance
         */
        WorldInfo.prototype.sectionTiles = 0;

        /**
         * WorldInfo worldHeightTiles.
         * @member {number} worldHeightTiles
         * @memberof coopgame.WorldInfo
         * @instance
         */
        WorldInfo.prototype.worldHeightTiles = 0;

        /**
         * WorldInfo firstSection.
         * @member {number} firstSection
         * @memberof coopgame.WorldInfo
         * @instance
         */
        WorldInfo.prototype.firstSection = 0;

        /**
         * WorldInfo lastSection.
         * @member {number} lastSection
         * @memberof coopgame.WorldInfo
         * @instance
         */
        WorldInfo.prototype.lastSection = 0;

        /**
         * Creates a new WorldInfo instance using the specified properties.
         * @function create
         * @memberof coopgame.WorldInfo
         * @static
         * @param {coopgame.IWorldInfo=} [properties] Properties to set
         * @returns {coopgame.WorldInfo} WorldInfo instance
         */
        WorldInfo.create = function create(properties) {
            return new WorldInfo(properties);
        };

        /**
         * Encodes the specified WorldInfo message. Does not implicitly {@link coopgame.WorldInfo.verify|verify} messages.
         * @function encode
         * @memberof coopgame.WorldInfo
         * @static
         * @param {coopgame.IWorldInfo} message WorldInfo message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        WorldInfo.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                writer.uint32(/* id 1, wireType 0 =*/8).uint32(message.seed);
            if (message.minX != null && Object.hasOwnProperty.call(message, "minX"))
                writer.uint32(/* id 2, wireType 0 =*/16).sint32(message.minX);
            if (message.maxX != null && Object.hasOwnProperty.call(message, "maxX"))
                writer.uint32(/* id 3, wireType 0 =*/24).sint32(message.maxX);
            if (message.groundY != null && Object.hasOwnProperty.call(message, "groundY"))
                writer.uint32(/* id 4, wireType 0 =*/32).sint32(message.groundY);
            if (message.platforms != null && message.platforms.length)
                for (var i = 0; i < message.platforms.length; ++i)
                    $root.coopgame.Platform.encode(message.platforms[i], writer.uint32(/* id 5, wireType 2 =*/42).fork(), q + 1).ldelim();
            if (message.layoutHash != null && Object.hasOwnProperty.call(message, "layoutHash"))
                writer.uint32(/* id 6, wireType 0 =*/48).uint32(message.layoutHash);
            if (message.tilePx != null && Object.hasOwnProperty.call(message, "tilePx"))
                writer.uint32(/* id 7, wireType 0 =*/56).sint32(message.tilePx);
            if (message.sectionTiles != null && Object.hasOwnProperty.call(message, "sectionTiles"))
                writer.uint32(/* id 8, wireType 0 =*/64).sint32(message.sectionTiles);
            if (message.worldHeightTiles != null && Object.hasOwnProperty.call(message, "worldHeightTiles"))
                writer.uint32(/* id 9, wireType 0 =*/72).sint32(message.worldHeightTiles);
            if (message.firstSection != null && Object.hasOwnProperty.call(message, "firstSection"))
                writer.uint32(/* id 10, wireType 0 =*/80).sint32(message.firstSection);
            if (message.lastSection != null && Object.hasOwnProperty.call(message, "lastSection"))
                writer.uint32(/* id 11, wireType 0 =*/88).sint32(message.lastSection);
            return writer;
        };

        /**
         * Encodes the specified WorldInfo message, length delimited. Does not implicitly {@link coopgame.WorldInfo.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.WorldInfo
         * @static
         * @param {coopgame.IWorldInfo} message WorldInfo message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        WorldInfo.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a WorldInfo message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.WorldInfo
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.WorldInfo} WorldInfo
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        WorldInfo.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.WorldInfo();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.seed = reader.uint32();
                        break;
                    }
                case 2: {
                        message.minX = reader.sint32();
                        break;
                    }
                case 3: {
                        message.maxX = reader.sint32();
                        break;
                    }
                case 4: {
                        message.groundY = reader.sint32();
                        break;
                    }
                case 5: {
                        if (!(message.platforms && message.platforms.length))
                            message.platforms = [];
                        message.platforms.push($root.coopgame.Platform.decode(reader, reader.uint32(), undefined, long + 1));
                        break;
                    }
                case 6: {
                        message.layoutHash = reader.uint32();
                        break;
                    }
                case 7: {
                        message.tilePx = reader.sint32();
                        break;
                    }
                case 8: {
                        message.sectionTiles = reader.sint32();
                        break;
                    }
                case 9: {
                        message.worldHeightTiles = reader.sint32();
                        break;
                    }
                case 10: {
                        message.firstSection = reader.sint32();
                        break;
                    }
                case 11: {
                        message.lastSection = reader.sint32();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a WorldInfo message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.WorldInfo
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.WorldInfo} WorldInfo
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        WorldInfo.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a WorldInfo message.
         * @function verify
         * @memberof coopgame.WorldInfo
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        WorldInfo.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                if (!$util.isInteger(message.seed))
                    return "seed: integer expected";
            if (message.minX != null && Object.hasOwnProperty.call(message, "minX"))
                if (!$util.isInteger(message.minX))
                    return "minX: integer expected";
            if (message.maxX != null && Object.hasOwnProperty.call(message, "maxX"))
                if (!$util.isInteger(message.maxX))
                    return "maxX: integer expected";
            if (message.groundY != null && Object.hasOwnProperty.call(message, "groundY"))
                if (!$util.isInteger(message.groundY))
                    return "groundY: integer expected";
            if (message.platforms != null && Object.hasOwnProperty.call(message, "platforms")) {
                if (!Array.isArray(message.platforms))
                    return "platforms: array expected";
                for (var i = 0; i < message.platforms.length; ++i) {
                    var error = $root.coopgame.Platform.verify(message.platforms[i], long + 1);
                    if (error)
                        return "platforms." + error;
                }
            }
            if (message.layoutHash != null && Object.hasOwnProperty.call(message, "layoutHash"))
                if (!$util.isInteger(message.layoutHash))
                    return "layoutHash: integer expected";
            if (message.tilePx != null && Object.hasOwnProperty.call(message, "tilePx"))
                if (!$util.isInteger(message.tilePx))
                    return "tilePx: integer expected";
            if (message.sectionTiles != null && Object.hasOwnProperty.call(message, "sectionTiles"))
                if (!$util.isInteger(message.sectionTiles))
                    return "sectionTiles: integer expected";
            if (message.worldHeightTiles != null && Object.hasOwnProperty.call(message, "worldHeightTiles"))
                if (!$util.isInteger(message.worldHeightTiles))
                    return "worldHeightTiles: integer expected";
            if (message.firstSection != null && Object.hasOwnProperty.call(message, "firstSection"))
                if (!$util.isInteger(message.firstSection))
                    return "firstSection: integer expected";
            if (message.lastSection != null && Object.hasOwnProperty.call(message, "lastSection"))
                if (!$util.isInteger(message.lastSection))
                    return "lastSection: integer expected";
            return null;
        };

        /**
         * Creates a WorldInfo message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.WorldInfo
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.WorldInfo} WorldInfo
         */
        WorldInfo.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.WorldInfo)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.WorldInfo: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.WorldInfo();
            if (object.seed != null)
                message.seed = object.seed >>> 0;
            if (object.minX != null)
                message.minX = object.minX | 0;
            if (object.maxX != null)
                message.maxX = object.maxX | 0;
            if (object.groundY != null)
                message.groundY = object.groundY | 0;
            if (object.platforms) {
                if (!Array.isArray(object.platforms))
                    throw TypeError(".coopgame.WorldInfo.platforms: array expected");
                message.platforms = [];
                for (var i = 0; i < object.platforms.length; ++i) {
                    if (!$util.isObject(object.platforms[i]))
                        throw TypeError(".coopgame.WorldInfo.platforms: object expected");
                    message.platforms[i] = $root.coopgame.Platform.fromObject(object.platforms[i], long + 1);
                }
            }
            if (object.layoutHash != null)
                message.layoutHash = object.layoutHash >>> 0;
            if (object.tilePx != null)
                message.tilePx = object.tilePx | 0;
            if (object.sectionTiles != null)
                message.sectionTiles = object.sectionTiles | 0;
            if (object.worldHeightTiles != null)
                message.worldHeightTiles = object.worldHeightTiles | 0;
            if (object.firstSection != null)
                message.firstSection = object.firstSection | 0;
            if (object.lastSection != null)
                message.lastSection = object.lastSection | 0;
            return message;
        };

        /**
         * Creates a plain object from a WorldInfo message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.WorldInfo
         * @static
         * @param {coopgame.WorldInfo} message WorldInfo
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        WorldInfo.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.arrays || options.defaults)
                object.platforms = [];
            if (options.defaults) {
                object.seed = 0;
                object.minX = 0;
                object.maxX = 0;
                object.groundY = 0;
                object.layoutHash = 0;
                object.tilePx = 0;
                object.sectionTiles = 0;
                object.worldHeightTiles = 0;
                object.firstSection = 0;
                object.lastSection = 0;
            }
            if (message.seed != null && Object.hasOwnProperty.call(message, "seed"))
                object.seed = message.seed;
            if (message.minX != null && Object.hasOwnProperty.call(message, "minX"))
                object.minX = message.minX;
            if (message.maxX != null && Object.hasOwnProperty.call(message, "maxX"))
                object.maxX = message.maxX;
            if (message.groundY != null && Object.hasOwnProperty.call(message, "groundY"))
                object.groundY = message.groundY;
            if (message.platforms && message.platforms.length) {
                object.platforms = [];
                for (var j = 0; j < message.platforms.length; ++j)
                    object.platforms[j] = $root.coopgame.Platform.toObject(message.platforms[j], options, q + 1);
            }
            if (message.layoutHash != null && Object.hasOwnProperty.call(message, "layoutHash"))
                object.layoutHash = message.layoutHash;
            if (message.tilePx != null && Object.hasOwnProperty.call(message, "tilePx"))
                object.tilePx = message.tilePx;
            if (message.sectionTiles != null && Object.hasOwnProperty.call(message, "sectionTiles"))
                object.sectionTiles = message.sectionTiles;
            if (message.worldHeightTiles != null && Object.hasOwnProperty.call(message, "worldHeightTiles"))
                object.worldHeightTiles = message.worldHeightTiles;
            if (message.firstSection != null && Object.hasOwnProperty.call(message, "firstSection"))
                object.firstSection = message.firstSection;
            if (message.lastSection != null && Object.hasOwnProperty.call(message, "lastSection"))
                object.lastSection = message.lastSection;
            return object;
        };

        /**
         * Converts this WorldInfo to JSON.
         * @function toJSON
         * @memberof coopgame.WorldInfo
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        WorldInfo.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for WorldInfo
         * @function getTypeUrl
         * @memberof coopgame.WorldInfo
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        WorldInfo.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.WorldInfo";
        };

        return WorldInfo;
    })();

    coopgame.TimeSync = (function() {

        /**
         * Properties of a TimeSync.
         * @memberof coopgame
         * @interface ITimeSync
         * @property {number|Long|null} [clientTimeMs] TimeSync clientTimeMs
         * @property {number|Long|null} [serverTimeMs] TimeSync serverTimeMs
         * @property {number|Long|null} [tick] TimeSync tick
         * @property {number|null} [tickHz] TimeSync tickHz
         */

        /**
         * Constructs a new TimeSync.
         * @memberof coopgame
         * @classdesc Represents a TimeSync.
         * @implements ITimeSync
         * @constructor
         * @param {coopgame.ITimeSync=} [properties] Properties to set
         */
        function TimeSync(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * TimeSync clientTimeMs.
         * @member {number|Long} clientTimeMs
         * @memberof coopgame.TimeSync
         * @instance
         */
        TimeSync.prototype.clientTimeMs = $util.Long ? $util.Long.fromBits(0,0,true) : 0;

        /**
         * TimeSync serverTimeMs.
         * @member {number|Long} serverTimeMs
         * @memberof coopgame.TimeSync
         * @instance
         */
        TimeSync.prototype.serverTimeMs = $util.Long ? $util.Long.fromBits(0,0,true) : 0;

        /**
         * TimeSync tick.
         * @member {number|Long} tick
         * @memberof coopgame.TimeSync
         * @instance
         */
        TimeSync.prototype.tick = $util.Long ? $util.Long.fromBits(0,0,true) : 0;

        /**
         * TimeSync tickHz.
         * @member {number} tickHz
         * @memberof coopgame.TimeSync
         * @instance
         */
        TimeSync.prototype.tickHz = 0;

        /**
         * Creates a new TimeSync instance using the specified properties.
         * @function create
         * @memberof coopgame.TimeSync
         * @static
         * @param {coopgame.ITimeSync=} [properties] Properties to set
         * @returns {coopgame.TimeSync} TimeSync instance
         */
        TimeSync.create = function create(properties) {
            return new TimeSync(properties);
        };

        /**
         * Encodes the specified TimeSync message. Does not implicitly {@link coopgame.TimeSync.verify|verify} messages.
         * @function encode
         * @memberof coopgame.TimeSync
         * @static
         * @param {coopgame.ITimeSync} message TimeSync message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        TimeSync.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.clientTimeMs != null && Object.hasOwnProperty.call(message, "clientTimeMs"))
                writer.uint32(/* id 1, wireType 0 =*/8).uint64(message.clientTimeMs);
            if (message.serverTimeMs != null && Object.hasOwnProperty.call(message, "serverTimeMs"))
                writer.uint32(/* id 2, wireType 0 =*/16).uint64(message.serverTimeMs);
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                writer.uint32(/* id 3, wireType 0 =*/24).uint64(message.tick);
            if (message.tickHz != null && Object.hasOwnProperty.call(message, "tickHz"))
                writer.uint32(/* id 4, wireType 0 =*/32).uint32(message.tickHz);
            return writer;
        };

        /**
         * Encodes the specified TimeSync message, length delimited. Does not implicitly {@link coopgame.TimeSync.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.TimeSync
         * @static
         * @param {coopgame.ITimeSync} message TimeSync message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        TimeSync.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a TimeSync message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.TimeSync
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.TimeSync} TimeSync
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        TimeSync.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.TimeSync();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.clientTimeMs = reader.uint64();
                        break;
                    }
                case 2: {
                        message.serverTimeMs = reader.uint64();
                        break;
                    }
                case 3: {
                        message.tick = reader.uint64();
                        break;
                    }
                case 4: {
                        message.tickHz = reader.uint32();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a TimeSync message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.TimeSync
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.TimeSync} TimeSync
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        TimeSync.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a TimeSync message.
         * @function verify
         * @memberof coopgame.TimeSync
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        TimeSync.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.clientTimeMs != null && Object.hasOwnProperty.call(message, "clientTimeMs"))
                if (!$util.isInteger(message.clientTimeMs) && !(message.clientTimeMs && $util.isInteger(message.clientTimeMs.low) && $util.isInteger(message.clientTimeMs.high)))
                    return "clientTimeMs: integer|Long expected";
            if (message.serverTimeMs != null && Object.hasOwnProperty.call(message, "serverTimeMs"))
                if (!$util.isInteger(message.serverTimeMs) && !(message.serverTimeMs && $util.isInteger(message.serverTimeMs.low) && $util.isInteger(message.serverTimeMs.high)))
                    return "serverTimeMs: integer|Long expected";
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (!$util.isInteger(message.tick) && !(message.tick && $util.isInteger(message.tick.low) && $util.isInteger(message.tick.high)))
                    return "tick: integer|Long expected";
            if (message.tickHz != null && Object.hasOwnProperty.call(message, "tickHz"))
                if (!$util.isInteger(message.tickHz))
                    return "tickHz: integer expected";
            return null;
        };

        /**
         * Creates a TimeSync message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.TimeSync
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.TimeSync} TimeSync
         */
        TimeSync.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.TimeSync)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.TimeSync: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.TimeSync();
            if (object.clientTimeMs != null)
                if ($util.Long)
                    message.clientTimeMs = $util.Long.fromValue(object.clientTimeMs, true);
                else if (typeof object.clientTimeMs === "string")
                    message.clientTimeMs = parseInt(object.clientTimeMs, 10);
                else if (typeof object.clientTimeMs === "number")
                    message.clientTimeMs = object.clientTimeMs;
                else if (typeof object.clientTimeMs === "object")
                    message.clientTimeMs = new $util.LongBits(object.clientTimeMs.low >>> 0, object.clientTimeMs.high >>> 0).toNumber(true);
            if (object.serverTimeMs != null)
                if ($util.Long)
                    message.serverTimeMs = $util.Long.fromValue(object.serverTimeMs, true);
                else if (typeof object.serverTimeMs === "string")
                    message.serverTimeMs = parseInt(object.serverTimeMs, 10);
                else if (typeof object.serverTimeMs === "number")
                    message.serverTimeMs = object.serverTimeMs;
                else if (typeof object.serverTimeMs === "object")
                    message.serverTimeMs = new $util.LongBits(object.serverTimeMs.low >>> 0, object.serverTimeMs.high >>> 0).toNumber(true);
            if (object.tick != null)
                if ($util.Long)
                    message.tick = $util.Long.fromValue(object.tick, true);
                else if (typeof object.tick === "string")
                    message.tick = parseInt(object.tick, 10);
                else if (typeof object.tick === "number")
                    message.tick = object.tick;
                else if (typeof object.tick === "object")
                    message.tick = new $util.LongBits(object.tick.low >>> 0, object.tick.high >>> 0).toNumber(true);
            if (object.tickHz != null)
                message.tickHz = object.tickHz >>> 0;
            return message;
        };

        /**
         * Creates a plain object from a TimeSync message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.TimeSync
         * @static
         * @param {coopgame.TimeSync} message TimeSync
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        TimeSync.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                if ($util.Long) {
                    var long = new $util.Long(0, 0, true);
                    object.clientTimeMs = options.longs === String ? long.toString() : options.longs === Number ? long.toNumber() : typeof BigInt !== "undefined" && options.longs === BigInt ? long.toBigInt() : long;
                } else
                    object.clientTimeMs = options.longs === String ? "0" : typeof BigInt !== "undefined" && options.longs === BigInt ? BigInt("0") : 0;
                if ($util.Long) {
                    var long = new $util.Long(0, 0, true);
                    object.serverTimeMs = options.longs === String ? long.toString() : options.longs === Number ? long.toNumber() : typeof BigInt !== "undefined" && options.longs === BigInt ? long.toBigInt() : long;
                } else
                    object.serverTimeMs = options.longs === String ? "0" : typeof BigInt !== "undefined" && options.longs === BigInt ? BigInt("0") : 0;
                if ($util.Long) {
                    var long = new $util.Long(0, 0, true);
                    object.tick = options.longs === String ? long.toString() : options.longs === Number ? long.toNumber() : typeof BigInt !== "undefined" && options.longs === BigInt ? long.toBigInt() : long;
                } else
                    object.tick = options.longs === String ? "0" : typeof BigInt !== "undefined" && options.longs === BigInt ? BigInt("0") : 0;
                object.tickHz = 0;
            }
            if (message.clientTimeMs != null && Object.hasOwnProperty.call(message, "clientTimeMs"))
                if (typeof BigInt !== "undefined" && options.longs === BigInt)
                    object.clientTimeMs = typeof message.clientTimeMs === "number" ? BigInt(message.clientTimeMs) : $util.Long.fromBits(message.clientTimeMs.low >>> 0, message.clientTimeMs.high >>> 0, true).toBigInt();
                else if (typeof message.clientTimeMs === "number")
                    object.clientTimeMs = options.longs === String ? String(message.clientTimeMs) : message.clientTimeMs;
                else
                    object.clientTimeMs = options.longs === String ? $util.Long.prototype.toString.call(message.clientTimeMs) : options.longs === Number ? new $util.LongBits(message.clientTimeMs.low >>> 0, message.clientTimeMs.high >>> 0).toNumber(true) : message.clientTimeMs;
            if (message.serverTimeMs != null && Object.hasOwnProperty.call(message, "serverTimeMs"))
                if (typeof BigInt !== "undefined" && options.longs === BigInt)
                    object.serverTimeMs = typeof message.serverTimeMs === "number" ? BigInt(message.serverTimeMs) : $util.Long.fromBits(message.serverTimeMs.low >>> 0, message.serverTimeMs.high >>> 0, true).toBigInt();
                else if (typeof message.serverTimeMs === "number")
                    object.serverTimeMs = options.longs === String ? String(message.serverTimeMs) : message.serverTimeMs;
                else
                    object.serverTimeMs = options.longs === String ? $util.Long.prototype.toString.call(message.serverTimeMs) : options.longs === Number ? new $util.LongBits(message.serverTimeMs.low >>> 0, message.serverTimeMs.high >>> 0).toNumber(true) : message.serverTimeMs;
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (typeof BigInt !== "undefined" && options.longs === BigInt)
                    object.tick = typeof message.tick === "number" ? BigInt(message.tick) : $util.Long.fromBits(message.tick.low >>> 0, message.tick.high >>> 0, true).toBigInt();
                else if (typeof message.tick === "number")
                    object.tick = options.longs === String ? String(message.tick) : message.tick;
                else
                    object.tick = options.longs === String ? $util.Long.prototype.toString.call(message.tick) : options.longs === Number ? new $util.LongBits(message.tick.low >>> 0, message.tick.high >>> 0).toNumber(true) : message.tick;
            if (message.tickHz != null && Object.hasOwnProperty.call(message, "tickHz"))
                object.tickHz = message.tickHz;
            return object;
        };

        /**
         * Converts this TimeSync to JSON.
         * @function toJSON
         * @memberof coopgame.TimeSync
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        TimeSync.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for TimeSync
         * @function getTypeUrl
         * @memberof coopgame.TimeSync
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        TimeSync.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.TimeSync";
        };

        return TimeSync;
    })();

    coopgame.PlayerInput = (function() {

        /**
         * Properties of a PlayerInput.
         * @memberof coopgame
         * @interface IPlayerInput
         * @property {number|null} [seq] PlayerInput seq
         * @property {number|null} [moveX] PlayerInput moveX
         * @property {number|null} [moveY] PlayerInput moveY
         * @property {number|null} [buttons] PlayerInput buttons
         * @property {number|null} [aimX] PlayerInput aimX
         * @property {number|null} [aimY] PlayerInput aimY
         */

        /**
         * Constructs a new PlayerInput.
         * @memberof coopgame
         * @classdesc Represents a PlayerInput.
         * @implements IPlayerInput
         * @constructor
         * @param {coopgame.IPlayerInput=} [properties] Properties to set
         */
        function PlayerInput(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * PlayerInput seq.
         * @member {number} seq
         * @memberof coopgame.PlayerInput
         * @instance
         */
        PlayerInput.prototype.seq = 0;

        /**
         * PlayerInput moveX.
         * @member {number} moveX
         * @memberof coopgame.PlayerInput
         * @instance
         */
        PlayerInput.prototype.moveX = 0;

        /**
         * PlayerInput moveY.
         * @member {number} moveY
         * @memberof coopgame.PlayerInput
         * @instance
         */
        PlayerInput.prototype.moveY = 0;

        /**
         * PlayerInput buttons.
         * @member {number} buttons
         * @memberof coopgame.PlayerInput
         * @instance
         */
        PlayerInput.prototype.buttons = 0;

        /**
         * PlayerInput aimX.
         * @member {number} aimX
         * @memberof coopgame.PlayerInput
         * @instance
         */
        PlayerInput.prototype.aimX = 0;

        /**
         * PlayerInput aimY.
         * @member {number} aimY
         * @memberof coopgame.PlayerInput
         * @instance
         */
        PlayerInput.prototype.aimY = 0;

        /**
         * Creates a new PlayerInput instance using the specified properties.
         * @function create
         * @memberof coopgame.PlayerInput
         * @static
         * @param {coopgame.IPlayerInput=} [properties] Properties to set
         * @returns {coopgame.PlayerInput} PlayerInput instance
         */
        PlayerInput.create = function create(properties) {
            return new PlayerInput(properties);
        };

        /**
         * Encodes the specified PlayerInput message. Does not implicitly {@link coopgame.PlayerInput.verify|verify} messages.
         * @function encode
         * @memberof coopgame.PlayerInput
         * @static
         * @param {coopgame.IPlayerInput} message PlayerInput message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        PlayerInput.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.seq != null && Object.hasOwnProperty.call(message, "seq"))
                writer.uint32(/* id 1, wireType 0 =*/8).uint32(message.seq);
            if (message.moveX != null && Object.hasOwnProperty.call(message, "moveX"))
                writer.uint32(/* id 2, wireType 0 =*/16).sint32(message.moveX);
            if (message.moveY != null && Object.hasOwnProperty.call(message, "moveY"))
                writer.uint32(/* id 3, wireType 0 =*/24).sint32(message.moveY);
            if (message.buttons != null && Object.hasOwnProperty.call(message, "buttons"))
                writer.uint32(/* id 4, wireType 0 =*/32).uint32(message.buttons);
            if (message.aimX != null && Object.hasOwnProperty.call(message, "aimX"))
                writer.uint32(/* id 5, wireType 0 =*/40).sint32(message.aimX);
            if (message.aimY != null && Object.hasOwnProperty.call(message, "aimY"))
                writer.uint32(/* id 6, wireType 0 =*/48).sint32(message.aimY);
            return writer;
        };

        /**
         * Encodes the specified PlayerInput message, length delimited. Does not implicitly {@link coopgame.PlayerInput.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.PlayerInput
         * @static
         * @param {coopgame.IPlayerInput} message PlayerInput message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        PlayerInput.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a PlayerInput message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.PlayerInput
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.PlayerInput} PlayerInput
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        PlayerInput.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.PlayerInput();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.seq = reader.uint32();
                        break;
                    }
                case 2: {
                        message.moveX = reader.sint32();
                        break;
                    }
                case 3: {
                        message.moveY = reader.sint32();
                        break;
                    }
                case 4: {
                        message.buttons = reader.uint32();
                        break;
                    }
                case 5: {
                        message.aimX = reader.sint32();
                        break;
                    }
                case 6: {
                        message.aimY = reader.sint32();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a PlayerInput message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.PlayerInput
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.PlayerInput} PlayerInput
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        PlayerInput.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a PlayerInput message.
         * @function verify
         * @memberof coopgame.PlayerInput
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        PlayerInput.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.seq != null && Object.hasOwnProperty.call(message, "seq"))
                if (!$util.isInteger(message.seq))
                    return "seq: integer expected";
            if (message.moveX != null && Object.hasOwnProperty.call(message, "moveX"))
                if (!$util.isInteger(message.moveX))
                    return "moveX: integer expected";
            if (message.moveY != null && Object.hasOwnProperty.call(message, "moveY"))
                if (!$util.isInteger(message.moveY))
                    return "moveY: integer expected";
            if (message.buttons != null && Object.hasOwnProperty.call(message, "buttons"))
                if (!$util.isInteger(message.buttons))
                    return "buttons: integer expected";
            if (message.aimX != null && Object.hasOwnProperty.call(message, "aimX"))
                if (!$util.isInteger(message.aimX))
                    return "aimX: integer expected";
            if (message.aimY != null && Object.hasOwnProperty.call(message, "aimY"))
                if (!$util.isInteger(message.aimY))
                    return "aimY: integer expected";
            return null;
        };

        /**
         * Creates a PlayerInput message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.PlayerInput
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.PlayerInput} PlayerInput
         */
        PlayerInput.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.PlayerInput)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.PlayerInput: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.PlayerInput();
            if (object.seq != null)
                message.seq = object.seq >>> 0;
            if (object.moveX != null)
                message.moveX = object.moveX | 0;
            if (object.moveY != null)
                message.moveY = object.moveY | 0;
            if (object.buttons != null)
                message.buttons = object.buttons >>> 0;
            if (object.aimX != null)
                message.aimX = object.aimX | 0;
            if (object.aimY != null)
                message.aimY = object.aimY | 0;
            return message;
        };

        /**
         * Creates a plain object from a PlayerInput message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.PlayerInput
         * @static
         * @param {coopgame.PlayerInput} message PlayerInput
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        PlayerInput.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.seq = 0;
                object.moveX = 0;
                object.moveY = 0;
                object.buttons = 0;
                object.aimX = 0;
                object.aimY = 0;
            }
            if (message.seq != null && Object.hasOwnProperty.call(message, "seq"))
                object.seq = message.seq;
            if (message.moveX != null && Object.hasOwnProperty.call(message, "moveX"))
                object.moveX = message.moveX;
            if (message.moveY != null && Object.hasOwnProperty.call(message, "moveY"))
                object.moveY = message.moveY;
            if (message.buttons != null && Object.hasOwnProperty.call(message, "buttons"))
                object.buttons = message.buttons;
            if (message.aimX != null && Object.hasOwnProperty.call(message, "aimX"))
                object.aimX = message.aimX;
            if (message.aimY != null && Object.hasOwnProperty.call(message, "aimY"))
                object.aimY = message.aimY;
            return object;
        };

        /**
         * Converts this PlayerInput to JSON.
         * @function toJSON
         * @memberof coopgame.PlayerInput
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        PlayerInput.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for PlayerInput
         * @function getTypeUrl
         * @memberof coopgame.PlayerInput
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        PlayerInput.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.PlayerInput";
        };

        return PlayerInput;
    })();

    coopgame.InputBatch = (function() {

        /**
         * Properties of an InputBatch.
         * @memberof coopgame
         * @interface IInputBatch
         * @property {number|null} [playerId] InputBatch playerId
         * @property {Array.<coopgame.IPlayerInput>|null} [inputs] InputBatch inputs
         */

        /**
         * Constructs a new InputBatch.
         * @memberof coopgame
         * @classdesc Represents an InputBatch.
         * @implements IInputBatch
         * @constructor
         * @param {coopgame.IInputBatch=} [properties] Properties to set
         */
        function InputBatch(properties) {
            this.inputs = [];
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * InputBatch playerId.
         * @member {number} playerId
         * @memberof coopgame.InputBatch
         * @instance
         */
        InputBatch.prototype.playerId = 0;

        /**
         * InputBatch inputs.
         * @member {Array.<coopgame.IPlayerInput>} inputs
         * @memberof coopgame.InputBatch
         * @instance
         */
        InputBatch.prototype.inputs = $util.emptyArray;

        /**
         * Creates a new InputBatch instance using the specified properties.
         * @function create
         * @memberof coopgame.InputBatch
         * @static
         * @param {coopgame.IInputBatch=} [properties] Properties to set
         * @returns {coopgame.InputBatch} InputBatch instance
         */
        InputBatch.create = function create(properties) {
            return new InputBatch(properties);
        };

        /**
         * Encodes the specified InputBatch message. Does not implicitly {@link coopgame.InputBatch.verify|verify} messages.
         * @function encode
         * @memberof coopgame.InputBatch
         * @static
         * @param {coopgame.IInputBatch} message InputBatch message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        InputBatch.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.playerId != null && Object.hasOwnProperty.call(message, "playerId"))
                writer.uint32(/* id 1, wireType 0 =*/8).uint32(message.playerId);
            if (message.inputs != null && message.inputs.length)
                for (var i = 0; i < message.inputs.length; ++i)
                    $root.coopgame.PlayerInput.encode(message.inputs[i], writer.uint32(/* id 2, wireType 2 =*/18).fork(), q + 1).ldelim();
            return writer;
        };

        /**
         * Encodes the specified InputBatch message, length delimited. Does not implicitly {@link coopgame.InputBatch.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.InputBatch
         * @static
         * @param {coopgame.IInputBatch} message InputBatch message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        InputBatch.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes an InputBatch message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.InputBatch
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.InputBatch} InputBatch
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        InputBatch.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.InputBatch();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.playerId = reader.uint32();
                        break;
                    }
                case 2: {
                        if (!(message.inputs && message.inputs.length))
                            message.inputs = [];
                        message.inputs.push($root.coopgame.PlayerInput.decode(reader, reader.uint32(), undefined, long + 1));
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes an InputBatch message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.InputBatch
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.InputBatch} InputBatch
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        InputBatch.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies an InputBatch message.
         * @function verify
         * @memberof coopgame.InputBatch
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        InputBatch.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.playerId != null && Object.hasOwnProperty.call(message, "playerId"))
                if (!$util.isInteger(message.playerId))
                    return "playerId: integer expected";
            if (message.inputs != null && Object.hasOwnProperty.call(message, "inputs")) {
                if (!Array.isArray(message.inputs))
                    return "inputs: array expected";
                for (var i = 0; i < message.inputs.length; ++i) {
                    var error = $root.coopgame.PlayerInput.verify(message.inputs[i], long + 1);
                    if (error)
                        return "inputs." + error;
                }
            }
            return null;
        };

        /**
         * Creates an InputBatch message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.InputBatch
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.InputBatch} InputBatch
         */
        InputBatch.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.InputBatch)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.InputBatch: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.InputBatch();
            if (object.playerId != null)
                message.playerId = object.playerId >>> 0;
            if (object.inputs) {
                if (!Array.isArray(object.inputs))
                    throw TypeError(".coopgame.InputBatch.inputs: array expected");
                message.inputs = [];
                for (var i = 0; i < object.inputs.length; ++i) {
                    if (!$util.isObject(object.inputs[i]))
                        throw TypeError(".coopgame.InputBatch.inputs: object expected");
                    message.inputs[i] = $root.coopgame.PlayerInput.fromObject(object.inputs[i], long + 1);
                }
            }
            return message;
        };

        /**
         * Creates a plain object from an InputBatch message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.InputBatch
         * @static
         * @param {coopgame.InputBatch} message InputBatch
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        InputBatch.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.arrays || options.defaults)
                object.inputs = [];
            if (options.defaults)
                object.playerId = 0;
            if (message.playerId != null && Object.hasOwnProperty.call(message, "playerId"))
                object.playerId = message.playerId;
            if (message.inputs && message.inputs.length) {
                object.inputs = [];
                for (var j = 0; j < message.inputs.length; ++j)
                    object.inputs[j] = $root.coopgame.PlayerInput.toObject(message.inputs[j], options, q + 1);
            }
            return object;
        };

        /**
         * Converts this InputBatch to JSON.
         * @function toJSON
         * @memberof coopgame.InputBatch
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        InputBatch.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for InputBatch
         * @function getTypeUrl
         * @memberof coopgame.InputBatch
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        InputBatch.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.InputBatch";
        };

        return InputBatch;
    })();

    coopgame.GameEvent = (function() {

        /**
         * Properties of a GameEvent.
         * @memberof coopgame
         * @interface IGameEvent
         * @property {number|null} [kind] GameEvent kind
         * @property {number|Long|null} [tick] GameEvent tick
         * @property {number|null} [entityId] GameEvent entityId
         * @property {number|null} [otherId] GameEvent otherId
         * @property {number|null} [x] GameEvent x
         * @property {number|null} [y] GameEvent y
         * @property {number|null} [a] GameEvent a
         * @property {number|null} [b] GameEvent b
         */

        /**
         * Constructs a new GameEvent.
         * @memberof coopgame
         * @classdesc Represents a GameEvent.
         * @implements IGameEvent
         * @constructor
         * @param {coopgame.IGameEvent=} [properties] Properties to set
         */
        function GameEvent(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * GameEvent kind.
         * @member {number} kind
         * @memberof coopgame.GameEvent
         * @instance
         */
        GameEvent.prototype.kind = 0;

        /**
         * GameEvent tick.
         * @member {number|Long} tick
         * @memberof coopgame.GameEvent
         * @instance
         */
        GameEvent.prototype.tick = $util.Long ? $util.Long.fromBits(0,0,true) : 0;

        /**
         * GameEvent entityId.
         * @member {number} entityId
         * @memberof coopgame.GameEvent
         * @instance
         */
        GameEvent.prototype.entityId = 0;

        /**
         * GameEvent otherId.
         * @member {number} otherId
         * @memberof coopgame.GameEvent
         * @instance
         */
        GameEvent.prototype.otherId = 0;

        /**
         * GameEvent x.
         * @member {number} x
         * @memberof coopgame.GameEvent
         * @instance
         */
        GameEvent.prototype.x = 0;

        /**
         * GameEvent y.
         * @member {number} y
         * @memberof coopgame.GameEvent
         * @instance
         */
        GameEvent.prototype.y = 0;

        /**
         * GameEvent a.
         * @member {number} a
         * @memberof coopgame.GameEvent
         * @instance
         */
        GameEvent.prototype.a = 0;

        /**
         * GameEvent b.
         * @member {number} b
         * @memberof coopgame.GameEvent
         * @instance
         */
        GameEvent.prototype.b = 0;

        /**
         * Creates a new GameEvent instance using the specified properties.
         * @function create
         * @memberof coopgame.GameEvent
         * @static
         * @param {coopgame.IGameEvent=} [properties] Properties to set
         * @returns {coopgame.GameEvent} GameEvent instance
         */
        GameEvent.create = function create(properties) {
            return new GameEvent(properties);
        };

        /**
         * Encodes the specified GameEvent message. Does not implicitly {@link coopgame.GameEvent.verify|verify} messages.
         * @function encode
         * @memberof coopgame.GameEvent
         * @static
         * @param {coopgame.IGameEvent} message GameEvent message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        GameEvent.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.kind != null && Object.hasOwnProperty.call(message, "kind"))
                writer.uint32(/* id 1, wireType 0 =*/8).uint32(message.kind);
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                writer.uint32(/* id 2, wireType 0 =*/16).uint64(message.tick);
            if (message.entityId != null && Object.hasOwnProperty.call(message, "entityId"))
                writer.uint32(/* id 3, wireType 0 =*/24).uint32(message.entityId);
            if (message.otherId != null && Object.hasOwnProperty.call(message, "otherId"))
                writer.uint32(/* id 4, wireType 0 =*/32).uint32(message.otherId);
            if (message.x != null && Object.hasOwnProperty.call(message, "x"))
                writer.uint32(/* id 5, wireType 0 =*/40).sint32(message.x);
            if (message.y != null && Object.hasOwnProperty.call(message, "y"))
                writer.uint32(/* id 6, wireType 0 =*/48).sint32(message.y);
            if (message.a != null && Object.hasOwnProperty.call(message, "a"))
                writer.uint32(/* id 7, wireType 0 =*/56).uint32(message.a);
            if (message.b != null && Object.hasOwnProperty.call(message, "b"))
                writer.uint32(/* id 8, wireType 0 =*/64).uint32(message.b);
            return writer;
        };

        /**
         * Encodes the specified GameEvent message, length delimited. Does not implicitly {@link coopgame.GameEvent.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.GameEvent
         * @static
         * @param {coopgame.IGameEvent} message GameEvent message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        GameEvent.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a GameEvent message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.GameEvent
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.GameEvent} GameEvent
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        GameEvent.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.GameEvent();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.kind = reader.uint32();
                        break;
                    }
                case 2: {
                        message.tick = reader.uint64();
                        break;
                    }
                case 3: {
                        message.entityId = reader.uint32();
                        break;
                    }
                case 4: {
                        message.otherId = reader.uint32();
                        break;
                    }
                case 5: {
                        message.x = reader.sint32();
                        break;
                    }
                case 6: {
                        message.y = reader.sint32();
                        break;
                    }
                case 7: {
                        message.a = reader.uint32();
                        break;
                    }
                case 8: {
                        message.b = reader.uint32();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a GameEvent message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.GameEvent
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.GameEvent} GameEvent
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        GameEvent.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a GameEvent message.
         * @function verify
         * @memberof coopgame.GameEvent
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        GameEvent.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.kind != null && Object.hasOwnProperty.call(message, "kind"))
                if (!$util.isInteger(message.kind))
                    return "kind: integer expected";
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (!$util.isInteger(message.tick) && !(message.tick && $util.isInteger(message.tick.low) && $util.isInteger(message.tick.high)))
                    return "tick: integer|Long expected";
            if (message.entityId != null && Object.hasOwnProperty.call(message, "entityId"))
                if (!$util.isInteger(message.entityId))
                    return "entityId: integer expected";
            if (message.otherId != null && Object.hasOwnProperty.call(message, "otherId"))
                if (!$util.isInteger(message.otherId))
                    return "otherId: integer expected";
            if (message.x != null && Object.hasOwnProperty.call(message, "x"))
                if (!$util.isInteger(message.x))
                    return "x: integer expected";
            if (message.y != null && Object.hasOwnProperty.call(message, "y"))
                if (!$util.isInteger(message.y))
                    return "y: integer expected";
            if (message.a != null && Object.hasOwnProperty.call(message, "a"))
                if (!$util.isInteger(message.a))
                    return "a: integer expected";
            if (message.b != null && Object.hasOwnProperty.call(message, "b"))
                if (!$util.isInteger(message.b))
                    return "b: integer expected";
            return null;
        };

        /**
         * Creates a GameEvent message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.GameEvent
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.GameEvent} GameEvent
         */
        GameEvent.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.GameEvent)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.GameEvent: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.GameEvent();
            if (object.kind != null)
                message.kind = object.kind >>> 0;
            if (object.tick != null)
                if ($util.Long)
                    message.tick = $util.Long.fromValue(object.tick, true);
                else if (typeof object.tick === "string")
                    message.tick = parseInt(object.tick, 10);
                else if (typeof object.tick === "number")
                    message.tick = object.tick;
                else if (typeof object.tick === "object")
                    message.tick = new $util.LongBits(object.tick.low >>> 0, object.tick.high >>> 0).toNumber(true);
            if (object.entityId != null)
                message.entityId = object.entityId >>> 0;
            if (object.otherId != null)
                message.otherId = object.otherId >>> 0;
            if (object.x != null)
                message.x = object.x | 0;
            if (object.y != null)
                message.y = object.y | 0;
            if (object.a != null)
                message.a = object.a >>> 0;
            if (object.b != null)
                message.b = object.b >>> 0;
            return message;
        };

        /**
         * Creates a plain object from a GameEvent message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.GameEvent
         * @static
         * @param {coopgame.GameEvent} message GameEvent
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        GameEvent.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.kind = 0;
                if ($util.Long) {
                    var long = new $util.Long(0, 0, true);
                    object.tick = options.longs === String ? long.toString() : options.longs === Number ? long.toNumber() : typeof BigInt !== "undefined" && options.longs === BigInt ? long.toBigInt() : long;
                } else
                    object.tick = options.longs === String ? "0" : typeof BigInt !== "undefined" && options.longs === BigInt ? BigInt("0") : 0;
                object.entityId = 0;
                object.otherId = 0;
                object.x = 0;
                object.y = 0;
                object.a = 0;
                object.b = 0;
            }
            if (message.kind != null && Object.hasOwnProperty.call(message, "kind"))
                object.kind = message.kind;
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (typeof BigInt !== "undefined" && options.longs === BigInt)
                    object.tick = typeof message.tick === "number" ? BigInt(message.tick) : $util.Long.fromBits(message.tick.low >>> 0, message.tick.high >>> 0, true).toBigInt();
                else if (typeof message.tick === "number")
                    object.tick = options.longs === String ? String(message.tick) : message.tick;
                else
                    object.tick = options.longs === String ? $util.Long.prototype.toString.call(message.tick) : options.longs === Number ? new $util.LongBits(message.tick.low >>> 0, message.tick.high >>> 0).toNumber(true) : message.tick;
            if (message.entityId != null && Object.hasOwnProperty.call(message, "entityId"))
                object.entityId = message.entityId;
            if (message.otherId != null && Object.hasOwnProperty.call(message, "otherId"))
                object.otherId = message.otherId;
            if (message.x != null && Object.hasOwnProperty.call(message, "x"))
                object.x = message.x;
            if (message.y != null && Object.hasOwnProperty.call(message, "y"))
                object.y = message.y;
            if (message.a != null && Object.hasOwnProperty.call(message, "a"))
                object.a = message.a;
            if (message.b != null && Object.hasOwnProperty.call(message, "b"))
                object.b = message.b;
            return object;
        };

        /**
         * Converts this GameEvent to JSON.
         * @function toJSON
         * @memberof coopgame.GameEvent
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        GameEvent.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for GameEvent
         * @function getTypeUrl
         * @memberof coopgame.GameEvent
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        GameEvent.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.GameEvent";
        };

        return GameEvent;
    })();

    coopgame.EventBatch = (function() {

        /**
         * Properties of an EventBatch.
         * @memberof coopgame
         * @interface IEventBatch
         * @property {Array.<coopgame.IGameEvent>|null} [events] EventBatch events
         */

        /**
         * Constructs a new EventBatch.
         * @memberof coopgame
         * @classdesc Represents an EventBatch.
         * @implements IEventBatch
         * @constructor
         * @param {coopgame.IEventBatch=} [properties] Properties to set
         */
        function EventBatch(properties) {
            this.events = [];
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * EventBatch events.
         * @member {Array.<coopgame.IGameEvent>} events
         * @memberof coopgame.EventBatch
         * @instance
         */
        EventBatch.prototype.events = $util.emptyArray;

        /**
         * Creates a new EventBatch instance using the specified properties.
         * @function create
         * @memberof coopgame.EventBatch
         * @static
         * @param {coopgame.IEventBatch=} [properties] Properties to set
         * @returns {coopgame.EventBatch} EventBatch instance
         */
        EventBatch.create = function create(properties) {
            return new EventBatch(properties);
        };

        /**
         * Encodes the specified EventBatch message. Does not implicitly {@link coopgame.EventBatch.verify|verify} messages.
         * @function encode
         * @memberof coopgame.EventBatch
         * @static
         * @param {coopgame.IEventBatch} message EventBatch message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        EventBatch.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.events != null && message.events.length)
                for (var i = 0; i < message.events.length; ++i)
                    $root.coopgame.GameEvent.encode(message.events[i], writer.uint32(/* id 1, wireType 2 =*/10).fork(), q + 1).ldelim();
            return writer;
        };

        /**
         * Encodes the specified EventBatch message, length delimited. Does not implicitly {@link coopgame.EventBatch.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.EventBatch
         * @static
         * @param {coopgame.IEventBatch} message EventBatch message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        EventBatch.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes an EventBatch message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.EventBatch
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.EventBatch} EventBatch
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        EventBatch.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.EventBatch();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        if (!(message.events && message.events.length))
                            message.events = [];
                        message.events.push($root.coopgame.GameEvent.decode(reader, reader.uint32(), undefined, long + 1));
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes an EventBatch message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.EventBatch
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.EventBatch} EventBatch
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        EventBatch.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies an EventBatch message.
         * @function verify
         * @memberof coopgame.EventBatch
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        EventBatch.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.events != null && Object.hasOwnProperty.call(message, "events")) {
                if (!Array.isArray(message.events))
                    return "events: array expected";
                for (var i = 0; i < message.events.length; ++i) {
                    var error = $root.coopgame.GameEvent.verify(message.events[i], long + 1);
                    if (error)
                        return "events." + error;
                }
            }
            return null;
        };

        /**
         * Creates an EventBatch message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.EventBatch
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.EventBatch} EventBatch
         */
        EventBatch.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.EventBatch)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.EventBatch: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.EventBatch();
            if (object.events) {
                if (!Array.isArray(object.events))
                    throw TypeError(".coopgame.EventBatch.events: array expected");
                message.events = [];
                for (var i = 0; i < object.events.length; ++i) {
                    if (!$util.isObject(object.events[i]))
                        throw TypeError(".coopgame.EventBatch.events: object expected");
                    message.events[i] = $root.coopgame.GameEvent.fromObject(object.events[i], long + 1);
                }
            }
            return message;
        };

        /**
         * Creates a plain object from an EventBatch message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.EventBatch
         * @static
         * @param {coopgame.EventBatch} message EventBatch
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        EventBatch.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.arrays || options.defaults)
                object.events = [];
            if (message.events && message.events.length) {
                object.events = [];
                for (var j = 0; j < message.events.length; ++j)
                    object.events[j] = $root.coopgame.GameEvent.toObject(message.events[j], options, q + 1);
            }
            return object;
        };

        /**
         * Converts this EventBatch to JSON.
         * @function toJSON
         * @memberof coopgame.EventBatch
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        EventBatch.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for EventBatch
         * @function getTypeUrl
         * @memberof coopgame.EventBatch
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        EventBatch.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.EventBatch";
        };

        return EventBatch;
    })();

    coopgame.LeaveRequest = (function() {

        /**
         * Properties of a LeaveRequest.
         * @memberof coopgame
         * @interface ILeaveRequest
         */

        /**
         * Constructs a new LeaveRequest.
         * @memberof coopgame
         * @classdesc Represents a LeaveRequest.
         * @implements ILeaveRequest
         * @constructor
         * @param {coopgame.ILeaveRequest=} [properties] Properties to set
         */
        function LeaveRequest(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * Creates a new LeaveRequest instance using the specified properties.
         * @function create
         * @memberof coopgame.LeaveRequest
         * @static
         * @param {coopgame.ILeaveRequest=} [properties] Properties to set
         * @returns {coopgame.LeaveRequest} LeaveRequest instance
         */
        LeaveRequest.create = function create(properties) {
            return new LeaveRequest(properties);
        };

        /**
         * Encodes the specified LeaveRequest message. Does not implicitly {@link coopgame.LeaveRequest.verify|verify} messages.
         * @function encode
         * @memberof coopgame.LeaveRequest
         * @static
         * @param {coopgame.ILeaveRequest} message LeaveRequest message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        LeaveRequest.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            return writer;
        };

        /**
         * Encodes the specified LeaveRequest message, length delimited. Does not implicitly {@link coopgame.LeaveRequest.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.LeaveRequest
         * @static
         * @param {coopgame.ILeaveRequest} message LeaveRequest message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        LeaveRequest.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a LeaveRequest message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.LeaveRequest
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.LeaveRequest} LeaveRequest
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        LeaveRequest.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.LeaveRequest();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a LeaveRequest message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.LeaveRequest
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.LeaveRequest} LeaveRequest
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        LeaveRequest.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a LeaveRequest message.
         * @function verify
         * @memberof coopgame.LeaveRequest
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        LeaveRequest.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            return null;
        };

        /**
         * Creates a LeaveRequest message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.LeaveRequest
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.LeaveRequest} LeaveRequest
         */
        LeaveRequest.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.LeaveRequest)
                return object;
            return new $root.coopgame.LeaveRequest();
        };

        /**
         * Creates a plain object from a LeaveRequest message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.LeaveRequest
         * @static
         * @param {coopgame.LeaveRequest} message LeaveRequest
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        LeaveRequest.toObject = function toObject() {
            return {};
        };

        /**
         * Converts this LeaveRequest to JSON.
         * @function toJSON
         * @memberof coopgame.LeaveRequest
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        LeaveRequest.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for LeaveRequest
         * @function getTypeUrl
         * @memberof coopgame.LeaveRequest
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        LeaveRequest.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.LeaveRequest";
        };

        return LeaveRequest;
    })();

    coopgame.Welcome = (function() {

        /**
         * Properties of a Welcome.
         * @memberof coopgame
         * @interface IWelcome
         * @property {number|Long|null} [tick] Welcome tick
         * @property {number|null} [playerId] Welcome playerId
         * @property {coopgame.ICharacterConfig|null} [config] Welcome config
         * @property {coopgame.IWorldInfo|null} [world] Welcome world
         * @property {coopgame.ITimeSync|null} [timeSync] Welcome timeSync
         */

        /**
         * Constructs a new Welcome.
         * @memberof coopgame
         * @classdesc Represents a Welcome.
         * @implements IWelcome
         * @constructor
         * @param {coopgame.IWelcome=} [properties] Properties to set
         */
        function Welcome(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * Welcome tick.
         * @member {number|Long} tick
         * @memberof coopgame.Welcome
         * @instance
         */
        Welcome.prototype.tick = $util.Long ? $util.Long.fromBits(0,0,true) : 0;

        /**
         * Welcome playerId.
         * @member {number} playerId
         * @memberof coopgame.Welcome
         * @instance
         */
        Welcome.prototype.playerId = 0;

        /**
         * Welcome config.
         * @member {coopgame.ICharacterConfig|null|undefined} config
         * @memberof coopgame.Welcome
         * @instance
         */
        Welcome.prototype.config = null;

        /**
         * Welcome world.
         * @member {coopgame.IWorldInfo|null|undefined} world
         * @memberof coopgame.Welcome
         * @instance
         */
        Welcome.prototype.world = null;

        /**
         * Welcome timeSync.
         * @member {coopgame.ITimeSync|null|undefined} timeSync
         * @memberof coopgame.Welcome
         * @instance
         */
        Welcome.prototype.timeSync = null;

        /**
         * Creates a new Welcome instance using the specified properties.
         * @function create
         * @memberof coopgame.Welcome
         * @static
         * @param {coopgame.IWelcome=} [properties] Properties to set
         * @returns {coopgame.Welcome} Welcome instance
         */
        Welcome.create = function create(properties) {
            return new Welcome(properties);
        };

        /**
         * Encodes the specified Welcome message. Does not implicitly {@link coopgame.Welcome.verify|verify} messages.
         * @function encode
         * @memberof coopgame.Welcome
         * @static
         * @param {coopgame.IWelcome} message Welcome message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        Welcome.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                writer.uint32(/* id 1, wireType 0 =*/8).uint64(message.tick);
            if (message.playerId != null && Object.hasOwnProperty.call(message, "playerId"))
                writer.uint32(/* id 2, wireType 0 =*/16).uint32(message.playerId);
            if (message.config != null && Object.hasOwnProperty.call(message, "config"))
                $root.coopgame.CharacterConfig.encode(message.config, writer.uint32(/* id 3, wireType 2 =*/26).fork(), q + 1).ldelim();
            if (message.world != null && Object.hasOwnProperty.call(message, "world"))
                $root.coopgame.WorldInfo.encode(message.world, writer.uint32(/* id 4, wireType 2 =*/34).fork(), q + 1).ldelim();
            if (message.timeSync != null && Object.hasOwnProperty.call(message, "timeSync"))
                $root.coopgame.TimeSync.encode(message.timeSync, writer.uint32(/* id 5, wireType 2 =*/42).fork(), q + 1).ldelim();
            return writer;
        };

        /**
         * Encodes the specified Welcome message, length delimited. Does not implicitly {@link coopgame.Welcome.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.Welcome
         * @static
         * @param {coopgame.IWelcome} message Welcome message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        Welcome.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a Welcome message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.Welcome
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.Welcome} Welcome
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        Welcome.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.Welcome();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.tick = reader.uint64();
                        break;
                    }
                case 2: {
                        message.playerId = reader.uint32();
                        break;
                    }
                case 3: {
                        message.config = $root.coopgame.CharacterConfig.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 4: {
                        message.world = $root.coopgame.WorldInfo.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 5: {
                        message.timeSync = $root.coopgame.TimeSync.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a Welcome message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.Welcome
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.Welcome} Welcome
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        Welcome.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a Welcome message.
         * @function verify
         * @memberof coopgame.Welcome
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        Welcome.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (!$util.isInteger(message.tick) && !(message.tick && $util.isInteger(message.tick.low) && $util.isInteger(message.tick.high)))
                    return "tick: integer|Long expected";
            if (message.playerId != null && Object.hasOwnProperty.call(message, "playerId"))
                if (!$util.isInteger(message.playerId))
                    return "playerId: integer expected";
            if (message.config != null && Object.hasOwnProperty.call(message, "config")) {
                var error = $root.coopgame.CharacterConfig.verify(message.config, long + 1);
                if (error)
                    return "config." + error;
            }
            if (message.world != null && Object.hasOwnProperty.call(message, "world")) {
                var error = $root.coopgame.WorldInfo.verify(message.world, long + 1);
                if (error)
                    return "world." + error;
            }
            if (message.timeSync != null && Object.hasOwnProperty.call(message, "timeSync")) {
                var error = $root.coopgame.TimeSync.verify(message.timeSync, long + 1);
                if (error)
                    return "timeSync." + error;
            }
            return null;
        };

        /**
         * Creates a Welcome message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.Welcome
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.Welcome} Welcome
         */
        Welcome.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.Welcome)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.Welcome: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.Welcome();
            if (object.tick != null)
                if ($util.Long)
                    message.tick = $util.Long.fromValue(object.tick, true);
                else if (typeof object.tick === "string")
                    message.tick = parseInt(object.tick, 10);
                else if (typeof object.tick === "number")
                    message.tick = object.tick;
                else if (typeof object.tick === "object")
                    message.tick = new $util.LongBits(object.tick.low >>> 0, object.tick.high >>> 0).toNumber(true);
            if (object.playerId != null)
                message.playerId = object.playerId >>> 0;
            if (object.config != null) {
                if (!$util.isObject(object.config))
                    throw TypeError(".coopgame.Welcome.config: object expected");
                message.config = $root.coopgame.CharacterConfig.fromObject(object.config, long + 1);
            }
            if (object.world != null) {
                if (!$util.isObject(object.world))
                    throw TypeError(".coopgame.Welcome.world: object expected");
                message.world = $root.coopgame.WorldInfo.fromObject(object.world, long + 1);
            }
            if (object.timeSync != null) {
                if (!$util.isObject(object.timeSync))
                    throw TypeError(".coopgame.Welcome.timeSync: object expected");
                message.timeSync = $root.coopgame.TimeSync.fromObject(object.timeSync, long + 1);
            }
            return message;
        };

        /**
         * Creates a plain object from a Welcome message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.Welcome
         * @static
         * @param {coopgame.Welcome} message Welcome
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        Welcome.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                if ($util.Long) {
                    var long = new $util.Long(0, 0, true);
                    object.tick = options.longs === String ? long.toString() : options.longs === Number ? long.toNumber() : typeof BigInt !== "undefined" && options.longs === BigInt ? long.toBigInt() : long;
                } else
                    object.tick = options.longs === String ? "0" : typeof BigInt !== "undefined" && options.longs === BigInt ? BigInt("0") : 0;
                object.playerId = 0;
                object.config = null;
                object.world = null;
                object.timeSync = null;
            }
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (typeof BigInt !== "undefined" && options.longs === BigInt)
                    object.tick = typeof message.tick === "number" ? BigInt(message.tick) : $util.Long.fromBits(message.tick.low >>> 0, message.tick.high >>> 0, true).toBigInt();
                else if (typeof message.tick === "number")
                    object.tick = options.longs === String ? String(message.tick) : message.tick;
                else
                    object.tick = options.longs === String ? $util.Long.prototype.toString.call(message.tick) : options.longs === Number ? new $util.LongBits(message.tick.low >>> 0, message.tick.high >>> 0).toNumber(true) : message.tick;
            if (message.playerId != null && Object.hasOwnProperty.call(message, "playerId"))
                object.playerId = message.playerId;
            if (message.config != null && Object.hasOwnProperty.call(message, "config"))
                object.config = $root.coopgame.CharacterConfig.toObject(message.config, options, q + 1);
            if (message.world != null && Object.hasOwnProperty.call(message, "world"))
                object.world = $root.coopgame.WorldInfo.toObject(message.world, options, q + 1);
            if (message.timeSync != null && Object.hasOwnProperty.call(message, "timeSync"))
                object.timeSync = $root.coopgame.TimeSync.toObject(message.timeSync, options, q + 1);
            return object;
        };

        /**
         * Converts this Welcome to JSON.
         * @function toJSON
         * @memberof coopgame.Welcome
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        Welcome.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for Welcome
         * @function getTypeUrl
         * @memberof coopgame.Welcome
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        Welcome.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.Welcome";
        };

        return Welcome;
    })();

    coopgame.SessionClosed = (function() {

        /**
         * Properties of a SessionClosed.
         * @memberof coopgame
         * @interface ISessionClosed
         * @property {string|null} [reason] SessionClosed reason
         * @property {number|Long|null} [tick] SessionClosed tick
         */

        /**
         * Constructs a new SessionClosed.
         * @memberof coopgame
         * @classdesc Represents a SessionClosed.
         * @implements ISessionClosed
         * @constructor
         * @param {coopgame.ISessionClosed=} [properties] Properties to set
         */
        function SessionClosed(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * SessionClosed reason.
         * @member {string} reason
         * @memberof coopgame.SessionClosed
         * @instance
         */
        SessionClosed.prototype.reason = "";

        /**
         * SessionClosed tick.
         * @member {number|Long} tick
         * @memberof coopgame.SessionClosed
         * @instance
         */
        SessionClosed.prototype.tick = $util.Long ? $util.Long.fromBits(0,0,true) : 0;

        /**
         * Creates a new SessionClosed instance using the specified properties.
         * @function create
         * @memberof coopgame.SessionClosed
         * @static
         * @param {coopgame.ISessionClosed=} [properties] Properties to set
         * @returns {coopgame.SessionClosed} SessionClosed instance
         */
        SessionClosed.create = function create(properties) {
            return new SessionClosed(properties);
        };

        /**
         * Encodes the specified SessionClosed message. Does not implicitly {@link coopgame.SessionClosed.verify|verify} messages.
         * @function encode
         * @memberof coopgame.SessionClosed
         * @static
         * @param {coopgame.ISessionClosed} message SessionClosed message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        SessionClosed.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.reason != null && Object.hasOwnProperty.call(message, "reason"))
                writer.uint32(/* id 1, wireType 2 =*/10).string(message.reason);
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                writer.uint32(/* id 2, wireType 0 =*/16).uint64(message.tick);
            return writer;
        };

        /**
         * Encodes the specified SessionClosed message, length delimited. Does not implicitly {@link coopgame.SessionClosed.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.SessionClosed
         * @static
         * @param {coopgame.ISessionClosed} message SessionClosed message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        SessionClosed.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a SessionClosed message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.SessionClosed
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.SessionClosed} SessionClosed
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        SessionClosed.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.SessionClosed();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.reason = reader.string();
                        break;
                    }
                case 2: {
                        message.tick = reader.uint64();
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a SessionClosed message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.SessionClosed
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.SessionClosed} SessionClosed
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        SessionClosed.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a SessionClosed message.
         * @function verify
         * @memberof coopgame.SessionClosed
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        SessionClosed.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            if (message.reason != null && Object.hasOwnProperty.call(message, "reason"))
                if (!$util.isString(message.reason))
                    return "reason: string expected";
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (!$util.isInteger(message.tick) && !(message.tick && $util.isInteger(message.tick.low) && $util.isInteger(message.tick.high)))
                    return "tick: integer|Long expected";
            return null;
        };

        /**
         * Creates a SessionClosed message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.SessionClosed
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.SessionClosed} SessionClosed
         */
        SessionClosed.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.SessionClosed)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.SessionClosed: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.SessionClosed();
            if (object.reason != null)
                message.reason = String(object.reason);
            if (object.tick != null)
                if ($util.Long)
                    message.tick = $util.Long.fromValue(object.tick, true);
                else if (typeof object.tick === "string")
                    message.tick = parseInt(object.tick, 10);
                else if (typeof object.tick === "number")
                    message.tick = object.tick;
                else if (typeof object.tick === "object")
                    message.tick = new $util.LongBits(object.tick.low >>> 0, object.tick.high >>> 0).toNumber(true);
            return message;
        };

        /**
         * Creates a plain object from a SessionClosed message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.SessionClosed
         * @static
         * @param {coopgame.SessionClosed} message SessionClosed
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        SessionClosed.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (options.defaults) {
                object.reason = "";
                if ($util.Long) {
                    var long = new $util.Long(0, 0, true);
                    object.tick = options.longs === String ? long.toString() : options.longs === Number ? long.toNumber() : typeof BigInt !== "undefined" && options.longs === BigInt ? long.toBigInt() : long;
                } else
                    object.tick = options.longs === String ? "0" : typeof BigInt !== "undefined" && options.longs === BigInt ? BigInt("0") : 0;
            }
            if (message.reason != null && Object.hasOwnProperty.call(message, "reason"))
                object.reason = message.reason;
            if (message.tick != null && Object.hasOwnProperty.call(message, "tick"))
                if (typeof BigInt !== "undefined" && options.longs === BigInt)
                    object.tick = typeof message.tick === "number" ? BigInt(message.tick) : $util.Long.fromBits(message.tick.low >>> 0, message.tick.high >>> 0, true).toBigInt();
                else if (typeof message.tick === "number")
                    object.tick = options.longs === String ? String(message.tick) : message.tick;
                else
                    object.tick = options.longs === String ? $util.Long.prototype.toString.call(message.tick) : options.longs === Number ? new $util.LongBits(message.tick.low >>> 0, message.tick.high >>> 0).toNumber(true) : message.tick;
            return object;
        };

        /**
         * Converts this SessionClosed to JSON.
         * @function toJSON
         * @memberof coopgame.SessionClosed
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        SessionClosed.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for SessionClosed
         * @function getTypeUrl
         * @memberof coopgame.SessionClosed
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        SessionClosed.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.SessionClosed";
        };

        return SessionClosed;
    })();

    coopgame.ClientMessage = (function() {

        /**
         * Properties of a ClientMessage.
         * @memberof coopgame
         * @interface IClientMessage
         * @property {coopgame.IInputBatch|null} [inputs] ClientMessage inputs
         * @property {coopgame.ITimeSync|null} [timeSync] ClientMessage timeSync
         * @property {coopgame.ILeaveRequest|null} [leave] ClientMessage leave
         */

        /**
         * Constructs a new ClientMessage.
         * @memberof coopgame
         * @classdesc Represents a ClientMessage.
         * @implements IClientMessage
         * @constructor
         * @param {coopgame.IClientMessage=} [properties] Properties to set
         */
        function ClientMessage(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * ClientMessage inputs.
         * @member {coopgame.IInputBatch|null|undefined} inputs
         * @memberof coopgame.ClientMessage
         * @instance
         */
        ClientMessage.prototype.inputs = null;

        /**
         * ClientMessage timeSync.
         * @member {coopgame.ITimeSync|null|undefined} timeSync
         * @memberof coopgame.ClientMessage
         * @instance
         */
        ClientMessage.prototype.timeSync = null;

        /**
         * ClientMessage leave.
         * @member {coopgame.ILeaveRequest|null|undefined} leave
         * @memberof coopgame.ClientMessage
         * @instance
         */
        ClientMessage.prototype.leave = null;

        // OneOf field names bound to virtual getters and setters
        var $oneOfFields;

        /**
         * ClientMessage body.
         * @member {"inputs"|"timeSync"|"leave"|undefined} body
         * @memberof coopgame.ClientMessage
         * @instance
         */
        Object.defineProperty(ClientMessage.prototype, "body", {
            get: $util.oneOfGetter($oneOfFields = ["inputs", "timeSync", "leave"]),
            set: $util.oneOfSetter($oneOfFields)
        });

        /**
         * Creates a new ClientMessage instance using the specified properties.
         * @function create
         * @memberof coopgame.ClientMessage
         * @static
         * @param {coopgame.IClientMessage=} [properties] Properties to set
         * @returns {coopgame.ClientMessage} ClientMessage instance
         */
        ClientMessage.create = function create(properties) {
            return new ClientMessage(properties);
        };

        /**
         * Encodes the specified ClientMessage message. Does not implicitly {@link coopgame.ClientMessage.verify|verify} messages.
         * @function encode
         * @memberof coopgame.ClientMessage
         * @static
         * @param {coopgame.IClientMessage} message ClientMessage message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        ClientMessage.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.inputs != null && Object.hasOwnProperty.call(message, "inputs"))
                $root.coopgame.InputBatch.encode(message.inputs, writer.uint32(/* id 1, wireType 2 =*/10).fork(), q + 1).ldelim();
            if (message.timeSync != null && Object.hasOwnProperty.call(message, "timeSync"))
                $root.coopgame.TimeSync.encode(message.timeSync, writer.uint32(/* id 2, wireType 2 =*/18).fork(), q + 1).ldelim();
            if (message.leave != null && Object.hasOwnProperty.call(message, "leave"))
                $root.coopgame.LeaveRequest.encode(message.leave, writer.uint32(/* id 3, wireType 2 =*/26).fork(), q + 1).ldelim();
            return writer;
        };

        /**
         * Encodes the specified ClientMessage message, length delimited. Does not implicitly {@link coopgame.ClientMessage.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.ClientMessage
         * @static
         * @param {coopgame.IClientMessage} message ClientMessage message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        ClientMessage.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a ClientMessage message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.ClientMessage
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.ClientMessage} ClientMessage
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        ClientMessage.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.ClientMessage();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.inputs = $root.coopgame.InputBatch.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 2: {
                        message.timeSync = $root.coopgame.TimeSync.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 3: {
                        message.leave = $root.coopgame.LeaveRequest.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a ClientMessage message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.ClientMessage
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.ClientMessage} ClientMessage
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        ClientMessage.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a ClientMessage message.
         * @function verify
         * @memberof coopgame.ClientMessage
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        ClientMessage.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            var properties = {};
            if (message.inputs != null && Object.hasOwnProperty.call(message, "inputs")) {
                properties.body = 1;
                {
                    var error = $root.coopgame.InputBatch.verify(message.inputs, long + 1);
                    if (error)
                        return "inputs." + error;
                }
            }
            if (message.timeSync != null && Object.hasOwnProperty.call(message, "timeSync")) {
                if (properties.body === 1)
                    return "body: multiple values";
                properties.body = 1;
                {
                    var error = $root.coopgame.TimeSync.verify(message.timeSync, long + 1);
                    if (error)
                        return "timeSync." + error;
                }
            }
            if (message.leave != null && Object.hasOwnProperty.call(message, "leave")) {
                if (properties.body === 1)
                    return "body: multiple values";
                properties.body = 1;
                {
                    var error = $root.coopgame.LeaveRequest.verify(message.leave, long + 1);
                    if (error)
                        return "leave." + error;
                }
            }
            return null;
        };

        /**
         * Creates a ClientMessage message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.ClientMessage
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.ClientMessage} ClientMessage
         */
        ClientMessage.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.ClientMessage)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.ClientMessage: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.ClientMessage();
            if (object.inputs != null) {
                if (!$util.isObject(object.inputs))
                    throw TypeError(".coopgame.ClientMessage.inputs: object expected");
                message.inputs = $root.coopgame.InputBatch.fromObject(object.inputs, long + 1);
            }
            if (object.timeSync != null) {
                if (!$util.isObject(object.timeSync))
                    throw TypeError(".coopgame.ClientMessage.timeSync: object expected");
                message.timeSync = $root.coopgame.TimeSync.fromObject(object.timeSync, long + 1);
            }
            if (object.leave != null) {
                if (!$util.isObject(object.leave))
                    throw TypeError(".coopgame.ClientMessage.leave: object expected");
                message.leave = $root.coopgame.LeaveRequest.fromObject(object.leave, long + 1);
            }
            return message;
        };

        /**
         * Creates a plain object from a ClientMessage message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.ClientMessage
         * @static
         * @param {coopgame.ClientMessage} message ClientMessage
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        ClientMessage.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (message.inputs != null && Object.hasOwnProperty.call(message, "inputs")) {
                object.inputs = $root.coopgame.InputBatch.toObject(message.inputs, options, q + 1);
                if (options.oneofs)
                    object.body = "inputs";
            }
            if (message.timeSync != null && Object.hasOwnProperty.call(message, "timeSync")) {
                object.timeSync = $root.coopgame.TimeSync.toObject(message.timeSync, options, q + 1);
                if (options.oneofs)
                    object.body = "timeSync";
            }
            if (message.leave != null && Object.hasOwnProperty.call(message, "leave")) {
                object.leave = $root.coopgame.LeaveRequest.toObject(message.leave, options, q + 1);
                if (options.oneofs)
                    object.body = "leave";
            }
            return object;
        };

        /**
         * Converts this ClientMessage to JSON.
         * @function toJSON
         * @memberof coopgame.ClientMessage
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        ClientMessage.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for ClientMessage
         * @function getTypeUrl
         * @memberof coopgame.ClientMessage
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        ClientMessage.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.ClientMessage";
        };

        return ClientMessage;
    })();

    coopgame.ServerMessage = (function() {

        /**
         * Properties of a ServerMessage.
         * @memberof coopgame
         * @interface IServerMessage
         * @property {coopgame.IWelcome|null} [welcome] ServerMessage welcome
         * @property {coopgame.ISnapshotUpdate|null} [update] ServerMessage update
         * @property {coopgame.ISnapshot|null} [snapshot] ServerMessage snapshot
         * @property {coopgame.IEventBatch|null} [events] ServerMessage events
         * @property {coopgame.ITimeSync|null} [timeSync] ServerMessage timeSync
         * @property {coopgame.IError|null} [error] ServerMessage error
         * @property {coopgame.ISessionClosed|null} [closed] ServerMessage closed
         */

        /**
         * Constructs a new ServerMessage.
         * @memberof coopgame
         * @classdesc Represents a ServerMessage.
         * @implements IServerMessage
         * @constructor
         * @param {coopgame.IServerMessage=} [properties] Properties to set
         */
        function ServerMessage(properties) {
            if (properties)
                for (var keys = Object.keys(properties), i = 0; i < keys.length; ++i)
                    if (properties[keys[i]] != null && keys[i] !== "__proto__")
                        this[keys[i]] = properties[keys[i]];
        }

        /**
         * ServerMessage welcome.
         * @member {coopgame.IWelcome|null|undefined} welcome
         * @memberof coopgame.ServerMessage
         * @instance
         */
        ServerMessage.prototype.welcome = null;

        /**
         * ServerMessage update.
         * @member {coopgame.ISnapshotUpdate|null|undefined} update
         * @memberof coopgame.ServerMessage
         * @instance
         */
        ServerMessage.prototype.update = null;

        /**
         * ServerMessage snapshot.
         * @member {coopgame.ISnapshot|null|undefined} snapshot
         * @memberof coopgame.ServerMessage
         * @instance
         */
        ServerMessage.prototype.snapshot = null;

        /**
         * ServerMessage events.
         * @member {coopgame.IEventBatch|null|undefined} events
         * @memberof coopgame.ServerMessage
         * @instance
         */
        ServerMessage.prototype.events = null;

        /**
         * ServerMessage timeSync.
         * @member {coopgame.ITimeSync|null|undefined} timeSync
         * @memberof coopgame.ServerMessage
         * @instance
         */
        ServerMessage.prototype.timeSync = null;

        /**
         * ServerMessage error.
         * @member {coopgame.IError|null|undefined} error
         * @memberof coopgame.ServerMessage
         * @instance
         */
        ServerMessage.prototype.error = null;

        /**
         * ServerMessage closed.
         * @member {coopgame.ISessionClosed|null|undefined} closed
         * @memberof coopgame.ServerMessage
         * @instance
         */
        ServerMessage.prototype.closed = null;

        // OneOf field names bound to virtual getters and setters
        var $oneOfFields;

        /**
         * ServerMessage body.
         * @member {"welcome"|"update"|"snapshot"|"events"|"timeSync"|"error"|"closed"|undefined} body
         * @memberof coopgame.ServerMessage
         * @instance
         */
        Object.defineProperty(ServerMessage.prototype, "body", {
            get: $util.oneOfGetter($oneOfFields = ["welcome", "update", "snapshot", "events", "timeSync", "error", "closed"]),
            set: $util.oneOfSetter($oneOfFields)
        });

        /**
         * Creates a new ServerMessage instance using the specified properties.
         * @function create
         * @memberof coopgame.ServerMessage
         * @static
         * @param {coopgame.IServerMessage=} [properties] Properties to set
         * @returns {coopgame.ServerMessage} ServerMessage instance
         */
        ServerMessage.create = function create(properties) {
            return new ServerMessage(properties);
        };

        /**
         * Encodes the specified ServerMessage message. Does not implicitly {@link coopgame.ServerMessage.verify|verify} messages.
         * @function encode
         * @memberof coopgame.ServerMessage
         * @static
         * @param {coopgame.IServerMessage} message ServerMessage message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        ServerMessage.encode = function encode(message, writer, q) {
            if (!writer)
                writer = $Writer.create();
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            if (message.welcome != null && Object.hasOwnProperty.call(message, "welcome"))
                $root.coopgame.Welcome.encode(message.welcome, writer.uint32(/* id 1, wireType 2 =*/10).fork(), q + 1).ldelim();
            if (message.update != null && Object.hasOwnProperty.call(message, "update"))
                $root.coopgame.SnapshotUpdate.encode(message.update, writer.uint32(/* id 2, wireType 2 =*/18).fork(), q + 1).ldelim();
            if (message.snapshot != null && Object.hasOwnProperty.call(message, "snapshot"))
                $root.coopgame.Snapshot.encode(message.snapshot, writer.uint32(/* id 3, wireType 2 =*/26).fork(), q + 1).ldelim();
            if (message.events != null && Object.hasOwnProperty.call(message, "events"))
                $root.coopgame.EventBatch.encode(message.events, writer.uint32(/* id 4, wireType 2 =*/34).fork(), q + 1).ldelim();
            if (message.timeSync != null && Object.hasOwnProperty.call(message, "timeSync"))
                $root.coopgame.TimeSync.encode(message.timeSync, writer.uint32(/* id 5, wireType 2 =*/42).fork(), q + 1).ldelim();
            if (message.error != null && Object.hasOwnProperty.call(message, "error"))
                $root.coopgame.Error.encode(message.error, writer.uint32(/* id 6, wireType 2 =*/50).fork(), q + 1).ldelim();
            if (message.closed != null && Object.hasOwnProperty.call(message, "closed"))
                $root.coopgame.SessionClosed.encode(message.closed, writer.uint32(/* id 7, wireType 2 =*/58).fork(), q + 1).ldelim();
            return writer;
        };

        /**
         * Encodes the specified ServerMessage message, length delimited. Does not implicitly {@link coopgame.ServerMessage.verify|verify} messages.
         * @function encodeDelimited
         * @memberof coopgame.ServerMessage
         * @static
         * @param {coopgame.IServerMessage} message ServerMessage message or plain object to encode
         * @param {$protobuf.Writer} [writer] Writer to encode to
         * @returns {$protobuf.Writer} Writer
         */
        ServerMessage.encodeDelimited = function encodeDelimited(message, writer) {
            return this.encode(message, writer && writer.len ? writer.fork() : writer).ldelim();
        };

        /**
         * Decodes a ServerMessage message from the specified reader or buffer.
         * @function decode
         * @memberof coopgame.ServerMessage
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @param {number} [length] Message length if known beforehand
         * @returns {coopgame.ServerMessage} ServerMessage
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        ServerMessage.decode = function decode(reader, length, error, long) {
            if (!(reader instanceof $Reader))
                reader = $Reader.create(reader);
            if (long === undefined)
                long = 0;
            if (long > $Reader.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var end, message;
            if (length === undefined)
                end = reader.len;
            else {
                end = reader.pos + length;
                if (end > reader.len)
                    throw RangeError("index out of range");
                length = reader.len;
                reader.len = end;
            }
            message = new $root.coopgame.ServerMessage();
            while (reader.pos < end) {
                var tag = reader.uint32();
                if (tag === error)
                    break;
                switch (tag >>> 3) {
                case 1: {
                        message.welcome = $root.coopgame.Welcome.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 2: {
                        message.update = $root.coopgame.SnapshotUpdate.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 3: {
                        message.snapshot = $root.coopgame.Snapshot.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 4: {
                        message.events = $root.coopgame.EventBatch.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 5: {
                        message.timeSync = $root.coopgame.TimeSync.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 6: {
                        message.error = $root.coopgame.Error.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                case 7: {
                        message.closed = $root.coopgame.SessionClosed.decode(reader, reader.uint32(), undefined, long + 1);
                        break;
                    }
                default:
                    reader.skipType(tag & 7, long);
                    break;
                }
            }
            if (length !== undefined) {
                if (reader.pos !== end)
                    throw RangeError("index out of range");
                reader.len = length;
            }
            return message;
        };

        /**
         * Decodes a ServerMessage message from the specified reader or buffer, length delimited.
         * @function decodeDelimited
         * @memberof coopgame.ServerMessage
         * @static
         * @param {$protobuf.Reader|Uint8Array} reader Reader or buffer to decode from
         * @returns {coopgame.ServerMessage} ServerMessage
         * @throws {Error} If the payload is not a reader or valid buffer
         * @throws {$protobuf.util.ProtocolError} If required fields are missing
         */
        ServerMessage.decodeDelimited = function decodeDelimited(reader) {
            if (!(reader instanceof $Reader))
                reader = new $Reader(reader);
            return this.decode(reader, reader.uint32());
        };

        /**
         * Verifies a ServerMessage message.
         * @function verify
         * @memberof coopgame.ServerMessage
         * @static
         * @param {Object.<string,*>} message Plain object to verify
         * @returns {string|null} `null` if valid, otherwise the reason why it is not
         */
        ServerMessage.verify = function verify(message, long) {
            if (typeof message !== "object" || message === null)
                return "object expected";
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                return "maximum nesting depth exceeded";
            var properties = {};
            if (message.welcome != null && Object.hasOwnProperty.call(message, "welcome")) {
                properties.body = 1;
                {
                    var error = $root.coopgame.Welcome.verify(message.welcome, long + 1);
                    if (error)
                        return "welcome." + error;
                }
            }
            if (message.update != null && Object.hasOwnProperty.call(message, "update")) {
                if (properties.body === 1)
                    return "body: multiple values";
                properties.body = 1;
                {
                    var error = $root.coopgame.SnapshotUpdate.verify(message.update, long + 1);
                    if (error)
                        return "update." + error;
                }
            }
            if (message.snapshot != null && Object.hasOwnProperty.call(message, "snapshot")) {
                if (properties.body === 1)
                    return "body: multiple values";
                properties.body = 1;
                {
                    var error = $root.coopgame.Snapshot.verify(message.snapshot, long + 1);
                    if (error)
                        return "snapshot." + error;
                }
            }
            if (message.events != null && Object.hasOwnProperty.call(message, "events")) {
                if (properties.body === 1)
                    return "body: multiple values";
                properties.body = 1;
                {
                    var error = $root.coopgame.EventBatch.verify(message.events, long + 1);
                    if (error)
                        return "events." + error;
                }
            }
            if (message.timeSync != null && Object.hasOwnProperty.call(message, "timeSync")) {
                if (properties.body === 1)
                    return "body: multiple values";
                properties.body = 1;
                {
                    var error = $root.coopgame.TimeSync.verify(message.timeSync, long + 1);
                    if (error)
                        return "timeSync." + error;
                }
            }
            if (message.error != null && Object.hasOwnProperty.call(message, "error")) {
                if (properties.body === 1)
                    return "body: multiple values";
                properties.body = 1;
                {
                    var error = $root.coopgame.Error.verify(message.error, long + 1);
                    if (error)
                        return "error." + error;
                }
            }
            if (message.closed != null && Object.hasOwnProperty.call(message, "closed")) {
                if (properties.body === 1)
                    return "body: multiple values";
                properties.body = 1;
                {
                    var error = $root.coopgame.SessionClosed.verify(message.closed, long + 1);
                    if (error)
                        return "closed." + error;
                }
            }
            return null;
        };

        /**
         * Creates a ServerMessage message from a plain object. Also converts values to their respective internal types.
         * @function fromObject
         * @memberof coopgame.ServerMessage
         * @static
         * @param {Object.<string,*>} object Plain object
         * @returns {coopgame.ServerMessage} ServerMessage
         */
        ServerMessage.fromObject = function fromObject(object, long) {
            if (object instanceof $root.coopgame.ServerMessage)
                return object;
            if (!$util.isObject(object))
                throw TypeError(".coopgame.ServerMessage: object expected");
            if (long === undefined)
                long = 0;
            if (long > $util.recursionLimit)
                throw Error("maximum nesting depth exceeded");
            var message = new $root.coopgame.ServerMessage();
            if (object.welcome != null) {
                if (!$util.isObject(object.welcome))
                    throw TypeError(".coopgame.ServerMessage.welcome: object expected");
                message.welcome = $root.coopgame.Welcome.fromObject(object.welcome, long + 1);
            }
            if (object.update != null) {
                if (!$util.isObject(object.update))
                    throw TypeError(".coopgame.ServerMessage.update: object expected");
                message.update = $root.coopgame.SnapshotUpdate.fromObject(object.update, long + 1);
            }
            if (object.snapshot != null) {
                if (!$util.isObject(object.snapshot))
                    throw TypeError(".coopgame.ServerMessage.snapshot: object expected");
                message.snapshot = $root.coopgame.Snapshot.fromObject(object.snapshot, long + 1);
            }
            if (object.events != null) {
                if (!$util.isObject(object.events))
                    throw TypeError(".coopgame.ServerMessage.events: object expected");
                message.events = $root.coopgame.EventBatch.fromObject(object.events, long + 1);
            }
            if (object.timeSync != null) {
                if (!$util.isObject(object.timeSync))
                    throw TypeError(".coopgame.ServerMessage.timeSync: object expected");
                message.timeSync = $root.coopgame.TimeSync.fromObject(object.timeSync, long + 1);
            }
            if (object.error != null) {
                if (!$util.isObject(object.error))
                    throw TypeError(".coopgame.ServerMessage.error: object expected");
                message.error = $root.coopgame.Error.fromObject(object.error, long + 1);
            }
            if (object.closed != null) {
                if (!$util.isObject(object.closed))
                    throw TypeError(".coopgame.ServerMessage.closed: object expected");
                message.closed = $root.coopgame.SessionClosed.fromObject(object.closed, long + 1);
            }
            return message;
        };

        /**
         * Creates a plain object from a ServerMessage message. Also converts values to other types if specified.
         * @function toObject
         * @memberof coopgame.ServerMessage
         * @static
         * @param {coopgame.ServerMessage} message ServerMessage
         * @param {$protobuf.IConversionOptions} [options] Conversion options
         * @returns {Object.<string,*>} Plain object
         */
        ServerMessage.toObject = function toObject(message, options, q) {
            if (!options)
                options = {};
            if (q === undefined)
                q = 0;
            if (q > $util.recursionLimit)
                throw Error("max depth exceeded");
            var object = {};
            if (message.welcome != null && Object.hasOwnProperty.call(message, "welcome")) {
                object.welcome = $root.coopgame.Welcome.toObject(message.welcome, options, q + 1);
                if (options.oneofs)
                    object.body = "welcome";
            }
            if (message.update != null && Object.hasOwnProperty.call(message, "update")) {
                object.update = $root.coopgame.SnapshotUpdate.toObject(message.update, options, q + 1);
                if (options.oneofs)
                    object.body = "update";
            }
            if (message.snapshot != null && Object.hasOwnProperty.call(message, "snapshot")) {
                object.snapshot = $root.coopgame.Snapshot.toObject(message.snapshot, options, q + 1);
                if (options.oneofs)
                    object.body = "snapshot";
            }
            if (message.events != null && Object.hasOwnProperty.call(message, "events")) {
                object.events = $root.coopgame.EventBatch.toObject(message.events, options, q + 1);
                if (options.oneofs)
                    object.body = "events";
            }
            if (message.timeSync != null && Object.hasOwnProperty.call(message, "timeSync")) {
                object.timeSync = $root.coopgame.TimeSync.toObject(message.timeSync, options, q + 1);
                if (options.oneofs)
                    object.body = "timeSync";
            }
            if (message.error != null && Object.hasOwnProperty.call(message, "error")) {
                object.error = $root.coopgame.Error.toObject(message.error, options, q + 1);
                if (options.oneofs)
                    object.body = "error";
            }
            if (message.closed != null && Object.hasOwnProperty.call(message, "closed")) {
                object.closed = $root.coopgame.SessionClosed.toObject(message.closed, options, q + 1);
                if (options.oneofs)
                    object.body = "closed";
            }
            return object;
        };

        /**
         * Converts this ServerMessage to JSON.
         * @function toJSON
         * @memberof coopgame.ServerMessage
         * @instance
         * @returns {Object.<string,*>} JSON object
         */
        ServerMessage.prototype.toJSON = function toJSON() {
            return this.constructor.toObject(this, $protobuf.util.toJSONOptions);
        };

        /**
         * Gets the default type url for ServerMessage
         * @function getTypeUrl
         * @memberof coopgame.ServerMessage
         * @static
         * @param {string} [typeUrlPrefix] your custom typeUrlPrefix(default "type.googleapis.com")
         * @returns {string} The default type url
         */
        ServerMessage.getTypeUrl = function getTypeUrl(typeUrlPrefix) {
            if (typeUrlPrefix === undefined) {
                typeUrlPrefix = "type.googleapis.com";
            }
            return typeUrlPrefix + "/coopgame.ServerMessage";
        };

        return ServerMessage;
    })();

    return coopgame;
})();

module.exports = $root;
