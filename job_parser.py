import os
import time
import requests
import concurrent.futures
from bs4 import BeautifulSoup
from google import genai
from google.genai import types
from pydantic import BaseModel
from threading import Lock

class JobAnalysis(BaseModel):
    is_real_job: bool
    job_title: str
    company_name: str
    reasoning: str

def get_page_text(url):
    try:
        headers = {
            'User-Agent': 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        }
        response = requests.get(url, headers=headers, timeout=15)
        response.raise_for_status()
        
        soup = BeautifulSoup(response.text, 'html.parser')
        for script in soup(["script", "style", "noscript"]):
            script.extract()
            
        text = soup.get_text(separator=' ', strip=True)
        return text[:30000] 
    except Exception as e:
        return f"ERROR_FETCH: {e}"

def analyze_job(text, client, model_name):
    prompt = """
    Hãy phân tích đoạn văn bản được trích xuất từ một trang web sau.
    Xác định xem đây có phải là một bài đăng tuyển dụng (job posting) thật không. Bất kể là ngành nghề hay vị trí nào.
    Trích xuất thêm Tên công việc và Tên công ty nếu có.
    """
    
    for attempt in range(5):
        try:
            response = client.models.generate_content(
                model=model_name,
                contents=[prompt, text],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=JobAnalysis,
                    temperature=0.1,
                ),
            )
            return response.parsed, None
        except Exception as e:
            error_str = str(e)
            if "429" in error_str or "exhausted" in error_str.lower() or "quota" in error_str.lower():
                time.sleep(10)
            else:
                return None, f"API_ERROR: {error_str}"
    return None, "API_TIMEOUT: Quá tải"

def process_url(url, client, model_name):
    text = get_page_text(url)
    if not text or text.startswith("ERROR_FETCH"):
         return url, False, None, text
         
    analysis, error_msg = analyze_job(text, client, model_name)
    if not analysis:
         return url, False, None, error_msg
         
    return url, True, analysis, None

def main():
    print("="*60)
    print("🤖 TOOL TÌM KIẾM JOB TỰ ĐỘNG BẰNG AI")
    print("="*60)
    
    api_key = input("🔑 Vui lòng copy và dán API Key vào đây rồi ấn Enter:\n👉 ").strip()
    
    if not api_key:
        print("❌ Lỗi: Bạn chưa nhập API Key!")
        return

    client = genai.Client(api_key=api_key)
    
    print("\n🔍 Đang kiểm tra API Key và quét tìm model AI phù hợp nhất...")
    selected_model = 'gemini-1.5-flash'
    try:
        models = client.models.list()
        available_models = [m.name for m in models]
        print("✅ Các model khả dụng trên tài khoản của bạn:")
        for m in available_models:
            print(f"  - {m}")
            
        # Tự động chọn model tốt nhất có sẵn
        for pref in ["gemini-1.5-flash", "gemini-2.0-flash", "gemini-1.5-pro", "gemini-pro"]:
            for m in available_models:
                if pref in m:
                    selected_model = m
                    break
            if selected_model != 'gemini-1.5-flash' or (selected_model == 'gemini-1.5-flash' and any("1.5-flash" in x for x in available_models)):
                break
                
        print(f"👉 ĐÃ CHỌN MODEL: {selected_model}")
    except Exception as e:
        print(f"⚠️ Lỗi khi list model (có thể do API Key hoặc mạng): {e}")
        print("👉 Vẫn sẽ dùng thử model mặc định: gemini-1.5-flash")
    
    input_file = "links.txt"
    output_file = "results.txt"
    
    if not os.path.exists(input_file):
        print(f"❌ Lỗi: Không tìm thấy file '{input_file}'")
        return

    with open(input_file, 'r') as f:
        urls = [line.strip() for line in f if line.strip()]

    print(f"\n🚀 Đang quét {len(urls)} links... Xin vui lòng chờ...")
    
    with open(output_file, 'w') as f:
        f.write("DANH SÁCH BÀI ĐĂNG TUYỂN DỤNG\n")
        f.write("="*50 + "\n\n")

    max_workers = 5 
    processed_count = 0
    lock = Lock()
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        future_to_url = {executor.submit(process_url, url, client, selected_model): url for url in urls}
        
        for future in concurrent.futures.as_completed(future_to_url):
            url = future_to_url[future]
            try:
                url, success, analysis, error_msg = future.result()
                
                with lock:
                    processed_count += 1
                    if processed_count % 10 == 0:
                        print(f"🔄 Đang xử lý: {processed_count}/{len(urls)} links...")
                
                if success and analysis and analysis.is_real_job:
                    with open(output_file, 'a') as f:
                        f.write(f"Tên: {analysis.company_name} - {analysis.job_title}\n")
                        f.write(f"Link: {url}\n\n")
                    print(f"✅ TÌM THẤY JOB: {analysis.company_name} - {analysis.job_title}")
                elif error_msg and "API_ERROR" in error_msg:
                    print(f"❌ LỖI AI: {error_msg}")
                    
            except Exception as exc:
                print(f"❌ Lỗi: {exc}")

    print(f"\n🎉 QUÉT XONG! Bạn hãy mở file '{output_file}' để xem kết quả nhé.")

if __name__ == "__main__":
    main()
