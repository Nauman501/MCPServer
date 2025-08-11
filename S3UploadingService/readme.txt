following is code done in 1st deeply analyze it that what is this for.

namespace DocumentSyncService.Models
{
    public class FileUploadResponse
    {
        public string DocumentID { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string S3ObjectKey { get; set; } = string.Empty;
        public string URL { get; set; } = string.Empty;
        public string FilePath { get; internal set; } = string.Empty;
    }
}
namespace DocumentSyncService.Models
{
    public class DocMetaData
    {
        public string Name { get; set; } = string.Empty;
        public DateTime? DOB { get; set; }
        public string DocumentCategory { get; set; } = string.Empty;
        public string FolderAlias { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public string ContentType { get; set; } = string.Empty;
        public bool OverWriteFile { get; set; } = false;
        public string FilePath { get; set; } = string.Empty;
        public string AdditionalData { get; set; } = string.Empty;
    }
}

using Amazon.Runtime;
using AWS.Common;
using AWSDBHelper;
using Microsoft.IdentityModel.Tokens;
using Newtonsoft.Json;
using Newtonsoft.Json.Linq;
using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using System.Security.Principal;
using WEBAPI.Model;
using WSDataModel.Model;
using static System.Runtime.InteropServices.JavaScript.JSType;
 
namespace WEBAPI.Common
{
    public class JWTTokenHandler
    {
        private JWTTokenHandler() { }
 
        private static JWTTokenHandler? _tokenManager;
        public static JWTTokenHandler Instance
        {
            get
            {
                if (_tokenManager == null)
                {
                    _tokenManager = new JWTTokenHandler();
                }
                return _tokenManager;
            }
        }
 
        internal string GenerateToken(Dictionary<string, string> claims)
        {
            string signingKey = ConfigurationHandler.Instance.AWSENVIRONMENT.Settings.JWTTokenKey;
            var securityKey = new SymmetricSecurityKey(EncodingHelper.GetBytes(signingKey));
            var signingCredentials = new SigningCredentials(securityKey, SecurityAlgorithms.HmacSha256);
            var securityToken = new JwtSecurityToken(claims: SetClaims(claims), expires: GetNZTimeZone().AddMinutes(2), signingCredentials: signingCredentials);
            return new JwtSecurityTokenHandler().WriteToken(securityToken);
        }
 
        private IEnumerable<Claim> SetClaims(Dictionary<string, string> userClaims)
        {
            List<Claim> claims = new();
            foreach (var item in userClaims)
            {
                claims.Add(new Claim(item.Key, item.Value));
            }
            return claims;
        }
 
        public T? GetTokenPayload<T>(string payloadToken, string? logID = null)
        {
            var tokenResult = ValidateToken(payloadToken, ConfigurationHandler.Instance.AWSENVIRONMENT.Settings.JWTTokenKey);
            if (tokenResult.Valid)
            {
                NLogHandler.Instance.LogInformation($"[{logID}]=> Token validated successfully. Payload Token:{payloadToken}");
                string[] split = payloadToken.Split('.');
                var jsonData = EncodingHelper.Base64DecodeToString(split[1]);
                var payloadDecoded = JsonConvert.DeserializeObject<T>(jsonData);
                NLogHandler.Instance.LogDebug($"[{logID}]=> Token Payload: ", payloadDecoded);
                return payloadDecoded;
            }
            return default;
        }
 
        internal TokenResponse ValidateToken(string jwtToken, string signingKey)
        {
            var response = new TokenResponse();
            try
            {
                var parts = jwtToken.Split('.');
                if (parts.Length != 3)
                {
                    response.Valid = false;
                    response.Message = "Token is not valid";
                    NLogHandler.Instance.LogInformation($"Provided token is not valid. Payload Token:{jwtToken}");
                    return response;
                }
                var tokenHandler = new JwtSecurityTokenHandler();
                var validationParameters = GetValidationParameters(signingKey);
 
                IPrincipal principal = tokenHandler.ValidateToken(jwtToken, validationParameters, out SecurityToken validatedToken);
                response.Valid = true;
            }
            catch (Exception exception)
            {
                response.Valid = false;
                response.Message = "Unable to authenticate token. Please provide valid token";
                NLogHandler.Instance.LogError($"Unable to authenticate token. Please provide valid token", exception);
            }
            return response;
        }
 
        private DateTime GetNZTimeZone()
        {
            var nzTimeZoneInfo = TimeZoneInfo.FindSystemTimeZoneById("New Zealand Standard Time");
            var utcNow = DateTime.UtcNow;
            var nzNow = TimeZoneInfo.ConvertTimeFromUtc(utcNow, nzTimeZoneInfo);
            return nzNow;
        }
 
        public T? DecodePayload<T>(string token)
        {
            string[] split = token.Split('.');
            var jsonData = EncodingHelper.Base64DecodeToString(split[1]);
            var payloadDecoded = JsonConvert.DeserializeObject<T>(jsonData);
            return payloadDecoded;
        }
 
        private TokenValidationParameters GetValidationParameters(string signingKey)
        {
            return new TokenValidationParameters
            {
                ValidateAudience = false,
                ValidateIssuer = false,
                ValidateIssuerSigningKey = true,
                IssuerSigningKey = new SymmetricSecurityKey(EncodingHelper.GetBytes(signingKey)),
                ValidateLifetime = false
            };
        }
    }
}
 


namespace WEBAPI.Authentication
{
    public class HMACProperties
    {
        public string ApplicationID { get; set; } = string.Empty;
        public string AMXPublicKey { get; set; } = string.Empty;
        public string RequestedMethod { get; set; } = string.Empty;
        public string RequestedURI { get; set; } = string.Empty;
        public string RequestedTimeStamp { get; set; } = string.Empty;
        public string Nonce { get; set; } = string.Empty;
        public string RequestContentBase64String { get; set; } = string.Empty;
        public string RequestSignatureBase64String { get; set; } = string.Empty;
    }
}

using Microsoft.AspNetCore.Authentication;
 
namespace WEBAPI.Authentication
{
    public class HMACAuthenticationOptions : AuthenticationSchemeOptions
    {
        public const string AUTHENTICATION_SCHEMA = "HMAC";
        public const string AUTHENTICATION_HEADER = "amx";
        public const ulong EXPIRY_TIME_IN_SECONDS = 600;
        public static DateTime EXPIRY_STARTING_YEAR = new DateTime(1970, 01, 01, 0, 0, 0, 0, DateTimeKind.Utc);
    }
}


using AWS.Common;
using AWSDBHelper;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Http.Headers;
using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Options;
using System.IO;
using System.Security.Claims;
using System.Security.Cryptography;
using System.Text;
using System.Text.Encodings.Web;
using System.Web;
using WEBAPI.Common;
using WSDataModel.DynamoTable;
using WSDataModel.Model;
using static System.Net.Mime.MediaTypeNames;
 
namespace WEBAPI.Authentication
{
    internal class HMACAuthenticationHandler : AuthenticationHandler<HMACAuthenticationOptions>
    {
        private readonly IMemoryCache _cache;
        private StringBuilder stringBuilder;
 
        public HMACAuthenticationHandler(IMemoryCache memoryCache, IOptionsMonitor<HMACAuthenticationOptions> options,
            ILoggerFactory logger, UrlEncoder encoder, ISystemClock clock) : base(options, logger, encoder, clock)
        {
            _cache = memoryCache;
            stringBuilder = new StringBuilder();
        }
 
        protected override async Task<AuthenticateResult> HandleAuthenticateAsync()
        {
            var authorizations = Context.Request.Headers["Authorization"];
            long startTimeStamp, endTimeStamp;
            startTimeStamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            stringBuilder.AppendLine($"AMX authentication request received. StartTime:{startTimeStamp.ToString()}");
            if (authorizations.Any())
            {
                var authorization = authorizations.First();
                if (authorization != null && authorization.StartsWith(HMACAuthenticationOptions.AUTHENTICATION_HEADER))
                {
                    var autherizationHeaderArray = GetAutherizationHeaderValues(authorization);
 
                    if (autherizationHeaderArray != null)
                    {
                        var appId = autherizationHeaderArray[0];
                        var incomingBase64Signature = autherizationHeaderArray[1];
                        var nonce = autherizationHeaderArray[2];
                        var requestTimeStamp = autherizationHeaderArray[3];
 
                        var request = Context.Request;
                        var isValid = IsValidRequest(request, appId, incomingBase64Signature, nonce, requestTimeStamp);
 
                        if (isValid)
                        {
                            endTimeStamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                            stringBuilder.AppendLine($"AMX header authorized. EndTime:{endTimeStamp.ToString()}, RequestTotalTime:{(endTimeStamp - startTimeStamp).ToString()}");
                            NLogHandler.Instance.LogInformation(stringBuilder.ToString());
                            var identity = new ClaimsIdentity(HMACAuthenticationOptions.AUTHENTICATION_SCHEMA);
                            var ticket = new AuthenticationTicket(new ClaimsPrincipal(identity), null, HMACAuthenticationOptions.AUTHENTICATION_SCHEMA);
                            return AuthenticateResult.Success(ticket);
                        }
                        endTimeStamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                        stringBuilder.AppendLine($"Incorrect'Authorization' header. EndTime:{endTimeStamp.ToString()}, RequestTotalTime:{(endTimeStamp - startTimeStamp).ToString()}");
                        NLogHandler.Instance.LogInformation(stringBuilder.ToString());
                        return AuthenticateResult.Fail("Incorrect'Authorization' header.");
                    }
                }
            }
            endTimeStamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            stringBuilder.AppendLine($"AMX header missing. EndTime:{endTimeStamp.ToString()}, RequestTotalTime:{(endTimeStamp - startTimeStamp).ToString()}");
            NLogHandler.Instance.LogInformation(stringBuilder.ToString());
            return AuthenticateResult.Fail("Missing or malformed 'Authorization' header.");
        }
 
        private bool IsValidRequest(HttpRequest request, string amxPublicKey, string incomingBase64Signature, string nonce, string requestTimeStamp)
        {
            string requestContentBase64String = "";
            string requestUri = HttpUtility.UrlEncode((request.Scheme + "://" + request.Host + request.Path).ToLower()); //http://localhost:43326/api/values
            string requestHttpMethod = request.Method;
 
            stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}] AMX Header. Public Key:{amxPublicKey}, Request Method:{requestHttpMethod}, Request Uri: {requestUri}," +
                $"Request TimeStamp: {requestTimeStamp}, Nonce: {nonce}");
 
            //Get Application Credentials
            stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}] Getting application client. Public Key {amxPublicKey}");
            WSDataModel.Model.Application? _application = Common.Utility.GetApplication(amxPublicKey).Result;
            if (_application == null)
            {
                stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}]  Client application not found against the amx public key: {amxPublicKey}");
                return false;
            }
            stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}]  Client application from dynamo against public key: {amxPublicKey}, application name: {_application.ApplicationName}");
            var sharedKey = _application.AMXPrivateKey;
            try
            {
                byte[] hash = ComputeHash(request.Body);
                if (hash != null)
                {
                    requestContentBase64String = Convert.ToBase64String(hash);
                }
                if (request.Body.CanSeek)
                    request.Body.Seek(0, SeekOrigin.Begin);
            }
            catch (Exception ex)
            {
                stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}] AMX Header request content issue.{ex.Message}");
            }
 
            stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}] AMX Header. Public Key:{amxPublicKey}, Request Method:{requestHttpMethod}, Request Uri: {requestUri}," +
                $"Request TimeStamp: {requestTimeStamp}, Nonce: {nonce}, Request Content:{requestContentBase64String}");
 
            if (IsReplayRequest(nonce, requestTimeStamp))
            {
                stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}] AMX Header. Replay request found.");
                return false;
            }
 
            var data = $"{amxPublicKey}{requestHttpMethod}{requestUri}{requestTimeStamp}{nonce}{requestContentBase64String}";
 
            var secretKeyBytes = Convert.FromBase64String(sharedKey);
 
            byte[] signature = Encoding.UTF8.GetBytes(data);
 
            using (var hmac = new HMACSHA256(secretKeyBytes))
            {
                byte[] signatureBytes = hmac.ComputeHash(signature);
                string requestSignatureBase64String = Convert.ToBase64String(signatureBytes);
                var requestHeader = new HMACProperties()
                {
                    ApplicationID = _application.ApplicationID,
                    AMXPublicKey = _application.AMXPublicKey,
                    RequestedMethod = requestHttpMethod,
                    RequestedURI = requestUri,
                    RequestedTimeStamp = requestTimeStamp,
                    Nonce = nonce,
                    RequestContentBase64String = requestContentBase64String,
                    RequestSignatureBase64String = requestSignatureBase64String
                };
                NLogHandler.Instance.LogDebug("Request Received Header Values:", requestHeader);
                stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}] AMX Header. IncommingSignature: {incomingBase64Signature}, RequestSignature{requestSignatureBase64String}");
                return incomingBase64Signature.Equals(requestSignatureBase64String, StringComparison.Ordinal);
            }
        }
 
        private bool IsReplayRequest(string nonce, string requestTimeStamp)
        {
            stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}] Checking if is reply request.");
            if (_cache.TryGetValue(nonce, out object _))
            {
                stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}] Replay request found in cache.");
                return true;
            }
            stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}] Replay request not found in cache. Comparing timestamp");
 
            TimeSpan currentTs = DateTime.UtcNow - HMACAuthenticationOptions.EXPIRY_STARTING_YEAR;
            var serverTotalSeconds = Convert.ToUInt64(currentTs.TotalSeconds);
            var requestTotalSeconds = Convert.ToUInt64(requestTimeStamp);
 
            if ((serverTotalSeconds - requestTotalSeconds) > HMACAuthenticationOptions.EXPIRY_TIME_IN_SECONDS)
            {
                stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}] Replay request Timestamp difference {(serverTotalSeconds - requestTotalSeconds)} is greater then {HMACAuthenticationOptions.EXPIRY_TIME_IN_SECONDS}." +
                    $"Nonce {nonce}, RequestTimeStamp {requestTimeStamp}, " +
                    $"Server Total Seconds: {serverTotalSeconds}, Request Total Seconds: {requestTotalSeconds}");
                return true;
            }
 
            _cache.Set(nonce, requestTimeStamp, DateTimeOffset.UtcNow.AddSeconds(HMACAuthenticationOptions.EXPIRY_TIME_IN_SECONDS));
 
            stringBuilder.AppendLine($"[{DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss.fff")}] Replay request: Nonce {nonce}, RequestTimeStamp {requestTimeStamp}, " +
                $"Server Total Seconds: {serverTotalSeconds}, Request Total Seconds: {requestTotalSeconds}");
            return false;
        }
 
        private static string[] GetAutherizationHeaderValues(string rawAuthzHeader)
        {
            var credArray = rawAuthzHeader.Split(' ')[1].Split(':');
            return credArray.Length == 4 ? credArray : null;
        }
 
        private static byte[] ComputeHash(Stream body)
        {
            using (var md5 = MD5.Create())
            {
                var content = GetBytes(body);
 
                byte[] hash = content.Length != 0
                    ? md5.ComputeHash(content)
                    : null;
                return hash;
            }
        }
 
        private static byte[] GetBytes(Stream input)
        {
            byte[] buffer = new byte[16 * 1024];
            using (var ms = new MemoryStream())
            {
                int read;
                while ((read = input.ReadAsync(buffer, 0, buffer.Length).Result) > 0)
                {
                    ms.Write(buffer, 0, read);
                }
                return ms.ToArray();
            }
        }
    }
}


using DocumentSyncService.Common;

using DocumentSyncService.Models;

using Newtonsoft.Json;

using System.IO;

using System.Net.Http.Json;



namespace DocumentSyncService.Service

{

    internal class FileUploadService

    {

        private readonly ILogger<Worker> _logger;

        public FileUploadService(ILogger<Worker> logger)

        {

            _logger = logger;

        }



        public async Task UploadFile(DocMetaData docMetaData)

        {

            try

            {

                _logger.LogDebug($"Starting file upload url process. FileName: {Path.GetFileName(docMetaData.FilePath)}");



                string url = AppSettings.Instance.DMSAPIurl + "/api/AWS/UploadFile";

                var tokenClaims = new Dictionary<string, string>

                                    {

                                        { "DocMetaData",JsonConvert.SerializeObject(docMetaData)},

                                    };



                string token = Authentication.JWTTokenHandler.Instance.GenerateToken(tokenClaims, AppSettings.Instance.JWTTokenKey);

                var commonParam = new

                {

                    Token = token

                };



                _logger.LogDebug($"Getting file upload url. FileName: {Path.GetFileName(docMetaData.FilePath)}");

                using var httpClient = new HttpClient(new Authentication.HMACDelegationHandler(_logger));

                HttpResponseMessage response = await httpClient.PostAsJsonAsync(url, commonParam);

                if (response.IsSuccessStatusCode)

                {

                    _logger.LogInformation($"File upload url received. FileName: {Path.GetFileName(docMetaData.FilePath)}, HTTP Status: {response.StatusCode}, Reason {response.ReasonPhrase}");

                    string responseString = await response.Content.ReadAsStringAsync();

                    if (!string.IsNullOrEmpty(responseString))

                    {

                        FileUploadResponse? fileUploadResponse = JsonConvert.DeserializeObject<FileUploadResponse>(responseString);

                        if (fileUploadResponse != null)

                        {

                            fileUploadResponse.FilePath = docMetaData.FilePath;

                            await UploadFileAsync(fileUploadResponse);

                        }

                    }

                }

                else

                {

                    string err = $"Error while getting file upload url. FileName: {Path.GetFileName(docMetaData.FilePath)}, HTTP Status: {response.StatusCode}, Reason {await response.Content.ReadAsStringAsync()}";

                    _logger.LogError(err);

                    DMSEvents.UpdateFileStatus(docMetaData, eFileUploadStatus.Fail);

                }

            }

            catch (Exception exception)

            {

                _logger.LogError(exception, $"Error while getting file upload url. FileName: {Path.GetFileName(docMetaData.FilePath)}");

                DMSEvents.UpdateFileStatus(docMetaData, eFileUploadStatus.Fail);

            }

        }



        private async Task UploadFileAsync(FileUploadResponse fileUploadResponse)

        {

            try

            {

                _logger.LogDebug($"Starting file upload process. FileName: {fileUploadResponse.FileName}");

                string ext = Path.GetExtension(fileUploadResponse.FilePath)?.ToLower().TrimStart('.') ?? string.Empty;



                if (!Common.DMSExtension.MIMETYPE.TryGetValue(ext, out var contentType))

                {

                    _logger.LogError($"Unsupported file extension: {ext}");

                    return;

                }



                using var httpClient = new HttpClient();



                // Read the file stream

                using var fileStream = new FileStream(fileUploadResponse.FilePath, FileMode.Open, FileAccess.Read);

                using var content = new StreamContent(fileStream);

                content.Headers.ContentType = new System.Net.Http.Headers.MediaTypeHeaderValue(contentType);



                // PUT request

                using var response = await httpClient.PutAsync(fileUploadResponse.URL, content);



                if (response.IsSuccessStatusCode)

                {

                    _logger.LogError($"File uploaded successfully. FileName: {fileUploadResponse.FileName}, Status: {response.StatusCode}");

                    DMSEvents.UpdateFileStatus(fileUploadResponse, eFileUploadStatus.Pass);

                }

                else

                {

                    _logger.LogError($"Failed to upload file. FileName: {fileUploadResponse.FileName}, Status: {response.StatusCode}, Reason: {response.ReasonPhrase}");

                    DMSEvents.UpdateFileStatus(fileUploadResponse, eFileUploadStatus.Fail);

                }

            }

            catch (Exception ex)

            {

                _logger.LogError(ex, $"Exception occurred while uploading file. FileName: {fileUploadResponse.FileName}");

                DMSEvents.UpdateFileStatus(fileUploadResponse, eFileUploadStatus.Fail);

            }

        }

    }

}

