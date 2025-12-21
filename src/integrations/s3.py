import io
import uuid

import boto3
from botocore.client import Config
from fastapi import UploadFile

from src.core.config import settings
from src.core.logger import logger


class S3Service:
    def __init__(self):
        # Логируем все параметры конфигурации
        logger.info(
            "Initializing S3 client with params: endpoint=%s, bucket=%s",
            settings.S3_ENDPOINT_URL,
            settings.S3_BUCKET_NAME,
        )

        self.s3 = boto3.client(
            "s3",
            endpoint_url=settings.S3_ENDPOINT_URL,
            aws_access_key_id=settings.S3_ACCESS_KEY,
            aws_secret_access_key=settings.S3_SECRET_KEY,
            config=Config(signature_version="s3"),
        )
        # Base bucket (fallback)
        self.bucket_name = settings.S3_BUCKET_NAME
        # Optional separate buckets
        self.bucket_name_user = settings.S3_BUCKET_NAME_USER or self.bucket_name
        self.bucket_name_admin = settings.S3_BUCKET_NAME_ADMIN or self.bucket_name

    def upload_bytes(
        self,
        data: bytes,
        key: str,
        *,
        content_type: str | None = None,
        acl: str = "public-read",
        bucket: str | None = None,
    ) -> str:
        """
        Upload raw bytes to S3 under a specific key. Returns the key.
        """
        try:
            extra_args = {"ACL": acl}
            if content_type:
                extra_args["ContentType"] = content_type
            file_obj = io.BytesIO(data)
            file_obj.seek(0)
            self.s3.upload_fileobj(
                file_obj, bucket or self.bucket_name, key, ExtraArgs=extra_args
            )
            return key
        except Exception as e:
            logger.error(
                "Failed to upload bytes to S3: key=%s err=%s",
                key,
                str(e),
                exc_info=True,
            )
            raise Exception(f"Failed to upload bytes to S3: {str(e)}")

    def upload_file(
        self,
        file: UploadFile,
        content_type: str | None = None,
        acl: str = "public-read",
        bucket: str | None = None,
    ) -> str:
        """
        Загружает файл в S3 и возвращает публичный URL
        """
        try:
            # Логируем информацию о файле
            logger.info(
                "Uploading file: name=%s, content_type=%s, size=%s",
                file.filename,
                file.content_type,
                file.size,
            )

            # Генерируем уникальный ключ для файла
            file_key = str(uuid.uuid4())
            logger.info("Generated file key: %s", file_key)

            # Подготавливаем параметры загрузки
            extra_args = {
                "ACL": acl,
                "ContentType": content_type or file.content_type,
            }
            logger.info("Upload extra args: %s", extra_args)

            # Загружаем файл
            target_bucket = bucket or self.bucket_name
            logger.info(
                "Starting upload to bucket=%s with key=%s", target_bucket, file_key
            )

            self.s3.upload_fileobj(
                file.file, target_bucket, file_key, ExtraArgs=extra_args
            )

            logger.info("File successfully uploaded")
            return file_key

        except Exception as e:
            logger.error(
                "Failed to upload file: %s. Error: %s",
                file.filename,
                str(e),
                exc_info=True,
            )
            raise Exception(f"Failed to upload file to S3: {str(e)}")

    def delete_file(self, file_key: str, *, bucket: str | None = None) -> bool:
        """
        Удаляет файл из S3
        """
        try:
            logger.info("Deleting file with key: %s", file_key)
            self.s3.delete_object(Bucket=(bucket or self.bucket_name), Key=file_key)
            logger.info("File successfully deleted")
            return True
        except Exception as e:
            logger.error(
                "Failed to delete file: %s. Error: %s", file_key, str(e), exc_info=True
            )
            raise Exception(f"Failed to delete file from S3: {str(e)}")

    def download_file(
        self, file_key: str, *, bucket: str | None = None
    ) -> tuple[io.BytesIO, str]:
        """
        Скачивает файл из S3 и возвращает его содержимое в виде BytesIO и content_type
        """
        try:
            logger.info("Downloading file with key: %s", file_key)

            # Получаем метаданные файла
            response = self.s3.head_object(
                Bucket=(bucket or self.bucket_name), Key=file_key
            )
            content_type = response.get("ContentType", "application/octet-stream")

            # Скачиваем файл
            file_obj = io.BytesIO()
            self.s3.download_fileobj((bucket or self.bucket_name), file_key, file_obj)

            # Перемещаем указатель в начало файла
            file_obj.seek(0)

            logger.info("File successfully downloaded")
            return file_obj, content_type

        except Exception as e:
            logger.error(
                "Failed to download file: %s. Error: %s",
                file_key,
                str(e),
                exc_info=True,
            )
            raise Exception(f"Failed to download file from S3: {str(e)}")


# Создаем глобальный экземпляр сервиса
s3_service = S3Service()
