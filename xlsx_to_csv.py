import boto3
import pandas as pd
import io

class Runner(object):

    @staticmethod
    def runner(file_object):
        """
        Generator-based runner function.
        Reads Excel files from S3, converts to CSV, uploads back to S3,
        and yields status messages.
        """

        # ================= CONFIG =================
        BUCKET_NAME = "------"
        INPUT_PREFIX = "aetna/aetna_enroll7_incremental_files/"
        OUTPUT_PREFIX = "aetna/aetna_enroll7_incremental_files/new_enroll7_parsed_csv_file/"

        # Initialize S3 client (credentials should come from env/IAM role)
        s3 = boto3.client("s3")

        # ============== HELPER FUNCTIONS ==============

        def list_excel_files():
            """List all .xlsx files under input prefix"""
            files = []
            continuation_token = None

            while True:
                if continuation_token:
                    response = s3.list_objects_v2(
                        Bucket=BUCKET_NAME,
                        Prefix=INPUT_PREFIX,
                        ContinuationToken=continuation_token
                    )
                else:
                    response = s3.list_objects_v2(
                        Bucket=BUCKET_NAME,
                        Prefix=INPUT_PREFIX
                    )

                if "Contents" in response:
                    for obj in response["Contents"]:
                        key = obj["Key"]
                        if key.lower().endswith(".xlsx"):
                            files.append(key)

                # Handle pagination
                if response.get("IsTruncated"):
                    continuation_token = response.get("NextContinuationToken")
                else:
                    break

            return files

        def convert_xlsx_to_csv(input_key):
            """Convert single Excel file to CSV and upload to S3"""

            # Read file from S3
            obj = s3.get_object(Bucket=BUCKET_NAME, Key=input_key)
            data = obj["Body"].read()

            # Load Excel into pandas (first sheet by default)
            df = pd.read_excel(io.BytesIO(data), engine="openpyxl")

            # Convert DataFrame to CSV (in-memory)
            csv_buffer = io.StringIO()
            df.to_csv(csv_buffer, index=False)

            # Create output file path
            filename = input_key.split("/")[-1].replace(".xlsx", ".csv")
            output_key = OUTPUT_PREFIX + filename

            # Upload CSV back to S3
            s3.put_object(
                Bucket=BUCKET_NAME,
                Key=output_key,
                Body=csv_buffer.getvalue()
            )

            return output_key

        # ================= MAIN EXECUTION =================

        yield "Starting Excel to CSV conversion process..."

        try:
            files = list_excel_files()

            if not files:
                yield "No Excel (.xlsx) files found in input path."
                return

            yield f"Found {len(files)} Excel file(s)."

            for file_key in files:
                yield f"Processing file: {file_key}"

                try:
                    output_key = convert_xlsx_to_csv(file_key)
                    yield f"SUCCESS: {file_key} -> {output_key}"

                except Exception as file_error:
                    yield f"ERROR processing {file_key}: {str(file_error)}"

            yield "Process completed successfully."

        except Exception as e:
            yield f"FATAL ERROR: {str(e)}"