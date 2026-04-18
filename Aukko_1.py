import requests
from bs4 import BeautifulSoup
import random
import re
import tkinter as tk
from tkinter import messagebox, scrolledtext
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
import time
import sys

# Import Selenium conditionally to avoid errors if not installed
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False

def get_headers():
    """Return a dictionary of headers to mimic a real browser"""
    return {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Accept-Encoding': 'gzip, deflate',
        'DNT': '1',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
        'Referer': 'https://www.google.com/',
    }

def get_random_user_agent():
    """Return a random user agent from a list"""
    user_agents = [
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:89.0) Gecko/20100101 Firefox/89.0',
        'Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:89.0) Gecko/20100101 Firefox/89.0',
    ]
    return {'User-Agent': random.choice(user_agents)}

def create_session():
    """Create a requests session with retry strategy"""
    session = requests.Session()
    
    # Configure retry strategy
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["HEAD", "GET", "OPTIONS"]
    )
    
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    
    return session

def has_too_many_numbers(sentence, max_number_ratio=0.3):
    """
    Check if a sentence has too many numbers.
    
    Args:
        sentence: The sentence to check
        max_number_ratio: Maximum allowed ratio of number characters to total characters
    
    Returns:
        True if sentence has too many numbers, False otherwise
    """
    if not sentence:
        return True
    
    # Count total characters (excluding spaces)
    total_chars = len(re.sub(r'\s', '', sentence))
    if total_chars == 0:
        return True
    
    # Count digit characters
    num_digits = len(re.findall(r'\d', sentence))
    
    # Calculate ratio
    digit_ratio = num_digits / total_chars
    
    # Also check for ISBN patterns and other common number sequences
    has_isbn = bool(re.search(r'ISBN\s*[\d\-]+', sentence, re.IGNORECASE))
    has_oclc = bool(re.search(r'OCLC\s*[\d\-]+', sentence, re.IGNORECASE))
    has_page_range = bool(re.search(r'\b\d+\s*[-–]\s*\d+\b', sentence))
    
    # Sentence has too many numbers if:
    # 1. Digit ratio exceeds threshold
    # 2. Contains ISBN/OCLC patterns
    # 3. Contains page ranges
    if digit_ratio > max_number_ratio or has_isbn or has_oclc or has_page_range:
        return True
    
    # Additional check: if sentence contains more than 3 separate number sequences
    number_sequences = re.findall(r'\b\d+(?:\.\d+)?\b', sentence)
    if len(number_sequences) > 3:
        return True
    
    return False

def scrape_webpage(url):
    """Scrape webpage using requests with enhanced headers and retry logic"""
    try:
        # Create session with headers and retry
        session = create_session()
        
        # Use random user agent
        headers = get_random_user_agent()
        headers.update(get_headers())
        
        # Add a random delay to mimic human behavior
        time.sleep(random.uniform(1, 2))
        
        # Send request with timeout
        response = session.get(url, headers=headers, timeout=15)
        
        if response.status_code != 200:
            messagebox.showerror("Error", f"Failed to retrieve the webpage. Status code: {response.status_code}")
            return None, None
        
        # Check if response is HTML
        content_type = response.headers.get('Content-Type', '').lower()
        if 'text/html' not in content_type and 'application/xhtml+xml' not in content_type:
            messagebox.showerror("Error", "URL does not point to an HTML page")
            return None, None
        
        # Parse the webpage content using BeautifulSoup
        soup = BeautifulSoup(response.content, 'html.parser')
        
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "header", "footer", "aside"]):
            script.decompose()
        
        # Extract all text from the webpage
        text = soup.get_text(separator=' ', strip=True)
        
        # Clean up excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Split the text into sentences using regex
        sentences = re.split(r'(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=\.|\?|\!)\s', text)
        
        # Filter out sentences
        filtered_sentences = []
        for s in sentences:
            s = s.strip()
            # Skip if too short
            if len(s.split()) <= 5:
                continue
            # Skip if too long (likely not a real sentence)
            if len(s) > 500:
                continue
            # Skip if contains too many numbers
            if has_too_many_numbers(s):
                continue
            # Skip if contains mostly non-alphabetic characters
            alphabetic_chars = len(re.findall(r'[a-zA-Z]', s))
            total_chars = len(re.sub(r'\s', '', s))
            if total_chars > 0 and alphabetic_chars / total_chars < 0.5:
                continue
            
            filtered_sentences.append(s)
        
        # Extract all words from the webpage
        words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())  # Only words with 3+ letters
        words = list(set(words))
        
        # Filter out common stop words
        common_words = {'the', 'and', 'for', 'are', 'but', 'not', 'you', 'all', 'any', 'can', 'her', 'was', 'one', 'our', 'out', 'day', 'get', 'has', 'him', 'his', 'how', 'man', 'new', 'now', 'old', 'see', 'two', 'who', 'boy', 'did', 'its', 'let', 'put', 'say', 'she', 'too', 'use'}
        words = [word for word in words if word not in common_words]
        
        if not filtered_sentences or not words:
            messagebox.showwarning("Warning", "Could not extract sufficient text from the webpage.")
        
        return filtered_sentences, words
        
    except requests.exceptions.Timeout:
        messagebox.showerror("Error", "Request timed out. Try again later.")
        return None, None
    except requests.exceptions.RequestException as e:
        messagebox.showerror("Error", f"Request failed: {str(e)}")
        return None, None
    except Exception as e:
        messagebox.showerror("Error", f"An error occurred during scraping: {str(e)}")
        return None, None

def scrape_with_selenium(url):
    """Use Selenium for JavaScript-heavy websites"""
    if not SELENIUM_AVAILABLE:
        messagebox.showerror("Error", "Selenium is not installed. Please install it with: pip install selenium")
        return None, None
    
    try:
        # Configure Chrome options
        chrome_options = Options()
        chrome_options.add_argument('--headless')  # Run in background
        chrome_options.add_argument('--no-sandbox')
        chrome_options.add_argument('--disable-dev-shm-usage')
        chrome_options.add_argument('--disable-blink-features=AutomationControlled')
        chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
        chrome_options.add_experimental_option('useAutomationExtension', False)
        
        # Add user agent
        chrome_options.add_argument('user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36')
        
        # Additional options to avoid detection
        chrome_options.add_argument('--disable-gpu')
        chrome_options.add_argument('--window-size=1920,1080')
        
        # Initialize driver
        try:
            driver = webdriver.Chrome(options=chrome_options)
        except Exception as e:
            messagebox.showerror("Error", f"Failed to start Chrome driver: {str(e)}\n\nPlease ensure you have:\n1. Chrome browser installed\n2. ChromeDriver downloaded from https://chromedriver.chromium.org/\n3. ChromeDriver in your PATH")
            return None, None
        
        try:
            # Execute JavaScript to hide automation
            driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
            
            # Navigate to URL
            driver.get(url)
            
            # Wait for page to load (with multiple strategies)
            time.sleep(3)
            
            # Try to wait for body to be present
            from selenium.webdriver.support.ui import WebDriverWait
            from selenium.webdriver.common.by import By
            from selenium.webdriver.support import expected_conditions as EC
            
            try:
                WebDriverWait(driver, 10).until(
                    EC.presence_of_element_located((By.TAG_NAME, "body"))
                )
            except:
                pass  # Continue even if wait fails
            
            # Scroll a bit to trigger lazy loading
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight/3);")
            time.sleep(1)
            driver.execute_script("window.scrollTo(0, document.body.scrollHeight/1.5);")
            time.sleep(1)
            
            # Get page source
            html = driver.page_source
            
        finally:
            driver.quit()
        
        # Parse with BeautifulSoup
        soup = BeautifulSoup(html, 'html.parser')
        
        # Remove script and style elements
        for script in soup(["script", "style", "nav", "header", "footer", "aside"]):
            script.decompose()
        
        # Extract text
        text = soup.get_text(separator=' ', strip=True)
        
        # Clean up excessive whitespace
        text = re.sub(r'\s+', ' ', text)
        
        # Process text
        sentences = re.split(r'(?<!\w\.\w.)(?<![A-Z][a-z]\.)(?<=\.|\?|\!)\s', text)
        
        # Filter out sentences
        filtered_sentences = []
        for s in sentences:
            s = s.strip()
            # Skip if too short
            if len(s.split()) <= 5:
                continue
            # Skip if too long (likely not a real sentence)
            if len(s) > 500:
                continue
            # Skip if contains too many numbers
            if has_too_many_numbers(s):
                continue
            # Skip if contains mostly non-alphabetic characters
            alphabetic_chars = len(re.findall(r'[a-zA-Z]', s))
            total_chars = len(re.sub(r'\s', '', s))
            if total_chars > 0 and alphabetic_chars / total_chars < 0.5:
                continue
            
            filtered_sentences.append(s)
        
        words = re.findall(r'\b[a-zA-Z]{3,}\b', text.lower())
        words = list(set(words))
        
        # Filter out common stop words
        common_words = {'the', 'and', 'for', 'are', 'but', 'not', 'you', 'all', 'any', 'can', 'her', 'was', 'one', 'our', 'out', 'day', 'get', 'has', 'him', 'his', 'how', 'man', 'new', 'now', 'old', 'see', 'two', 'who', 'boy', 'did', 'its', 'let', 'put', 'say', 'she', 'too', 'use'}
        words = [word for word in words if word not in common_words]
        
        if not filtered_sentences or not words:
            messagebox.showwarning("Warning", "Could not extract sufficient text from the webpage.")
        
        return filtered_sentences, words
        
    except Exception as e:
        messagebox.showerror("Error", f"Selenium scraping failed: {str(e)}")
        return None, None

def create_fill_in_the_blank(sentence, all_words):
    # Split the sentence into words
    words = sentence.split()
    
    # Choose a random word to blank out (not punctuation, at least 3 letters)
    eligible_words = [word for word in words if len(word) >= 4 and word.isalnum()]
    if not eligible_words:
        # Fallback to any word with at least 3 letters
        eligible_words = [word for word in words if len(word) >= 3 and word.isalnum()]
    
    if not eligible_words:
        return None
    
    word_to_blank = random.choice(eligible_words)
    
    # Replace the chosen word with a blank
    blanked_sentence = sentence.replace(word_to_blank, "______", 1)
    
    # Clean the word (remove punctuation)
    clean_word = re.sub(r'[^\w\s]', '', word_to_blank).lower()
    
    # Generate wrong answers from similar length words
    similar_words = [word for word in all_words if len(word) >= 3 and word != clean_word]
    
    if len(similar_words) >= 4:
        wrong_answers = random.sample(similar_words, 4)
    else:
        # If not enough similar words, use any words
        wrong_answers = random.sample([word for word in all_words if word != clean_word], min(4, len(all_words)-1))
    
    # Combine correct and wrong answers
    options = wrong_answers + [clean_word]
    random.shuffle(options)
    
    return blanked_sentence, word_to_blank, options

class LanguageLearningApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Language Learning Program - Enhanced Scraper")
        self.root.grid_rowconfigure(0, weight=1)
        self.root.grid_columnconfigure(1, weight=1)
        
        # Variables
        self.sentences = []
        self.all_words = []
        self.current_sentence = ""
        self.correct_answer = ""
        self.options = []
        self.saved_sentences = []
        
        # Left Frame for Saved Sentences
        self.left_frame = tk.Frame(root, width=300, bg="lightgray")
        self.left_frame.grid(row=0, column=0, sticky="nsew", padx=(0, 5))
        self.left_frame.grid_propagate(False)
        self.left_frame.grid_rowconfigure(1, weight=1)
        self.left_frame.grid_columnconfigure(0, weight=1)
        
        # Label for saved sentences
        self.saved_label = tk.Label(self.left_frame, text="Saved Sentences", bg="lightgray", font=("Arial", 12, "bold"))
        self.saved_label.grid(row=0, column=0, pady=10, sticky="ew")
        
        # Scrollable Text widget for saved sentences
        self.saved_text = scrolledtext.ScrolledText(
            self.left_frame, 
            width=35, 
            height=20,
            wrap=tk.WORD,
            font=("Arial", 10),
            bg="white"
        )
        self.saved_text.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self.saved_text.config(state=tk.DISABLED)
        
        # Right Frame for Main Content
        self.right_frame = tk.Frame(root)
        self.right_frame.grid(row=0, column=1, sticky="nsew", padx=(5, 0))
        self.right_frame.grid_rowconfigure(3, weight=1)
        self.right_frame.grid_columnconfigure(0, weight=1)
        
        # Top section for URL input
        self.top_frame = tk.Frame(self.right_frame)
        self.top_frame.grid(row=0, column=0, sticky="ew", pady=10)
        self.top_frame.grid_columnconfigure(1, weight=1)
        
        self.url_label = tk.Label(self.top_frame, text="Enter URL:")
        self.url_label.grid(row=0, column=0, padx=(10, 5), pady=5, sticky="w")
        
        self.url_entry = tk.Entry(self.top_frame, width=50)
        self.url_entry.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        self.url_entry.insert(0, "https://en.wikipedia.org/wiki/Python_(programming_language)")
        
        self.start_button = tk.Button(self.top_frame, text="Start", command=self.start_program, width=10, bg="lightblue")
        self.start_button.grid(row=0, column=2, padx=(5, 10), pady=5, sticky="e")
        
        # Info label
        self.info_label = tk.Label(self.top_frame, text="", fg="gray")
        self.info_label.grid(row=1, column=0, columnspan=3, padx=10, pady=(0, 5), sticky="w")
        
        # Question Frame
        self.question_frame = tk.Frame(self.right_frame, relief=tk.RAISED, borderwidth=2, bg="white")
        self.question_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=(10, 20))
        self.question_frame.grid_columnconfigure(0, weight=1)
        
        self.question_label = tk.Label(
            self.question_frame, 
            text="Click 'Start' to begin. Enter a URL above.", 
            wraplength=500,
            justify="left",
            font=("Arial", 12),
            padx=20,
            pady=20,
            bg="white"
        )
        self.question_label.grid(row=0, column=0, sticky="w")
        
        # Options Frame
        self.options_frame = tk.Frame(self.right_frame)
        self.options_frame.grid(row=2, column=0, sticky="nsew", padx=10, pady=10)
        self.options_frame.grid_columnconfigure(0, weight=1)
        
        self.option_buttons = []
        colors = ["#f0f0f0", "#e8e8e8", "#f0f0f0", "#e8e8e8", "#f0f0f0"]
        for i in range(5):
            button = tk.Button(
                self.options_frame, 
                text="", 
                wraplength=500,
                justify="center",
                anchor="center",
                font=("Arial", 10),
                bg=colors[i],
                command=lambda i=i: self.check_answer(i)
            )
            button.grid(row=i, column=0, sticky="ew", pady=2, ipady=8)
            self.option_buttons.append(button)
        
        # Bottom Frame for Next Button and Stats
        self.bottom_frame = tk.Frame(self.right_frame)
        self.bottom_frame.grid(row=3, column=0, sticky="se", pady=10)
        self.bottom_frame.grid_columnconfigure(0, weight=1)
        
        # Stats label
        self.stats_label = tk.Label(self.bottom_frame, text="", font=("Arial", 9), fg="gray")
        self.stats_label.grid(row=0, column=0, sticky="w", padx=10)
        
        # Next button
        self.next_button = tk.Button(self.bottom_frame, text="Next Question", 
                                    command=self.next_question, 
                                    state=tk.DISABLED,
                                    width=15,
                                    font=("Arial", 10, "bold"),
                                    bg="#4CAF50",
                                    fg="white")
        self.next_button.grid(row=0, column=1, padx=10, pady=10)
        
        # Bind window resize event
        self.root.bind("<Configure>", self.on_window_resize)
        
        # Update info label
        self.update_info_label()
    
    def update_info_label(self):
        """Update the information label about available features"""
        if SELENIUM_AVAILABLE:
            self.info_label.config(text="✓ Standard scraping + Selenium backup available (number filtering enabled)")
        else:
            self.info_label.config(text="⚠ Selenium not installed. For JS-heavy sites, install: pip install selenium")
    
    def start_program(self):
        url = self.url_entry.get().strip()
        if not url:
            messagebox.showerror("Error", "Please enter a valid URL.")
            return
        
        # Add http:// if not present
        if not url.startswith(('http://', 'https://')):
            url = 'https://' + url
        
        # Update URL entry
        self.url_entry.delete(0, tk.END)
        self.url_entry.insert(0, url)
        
        # Show loading message
        self.question_label.config(text="Scraping webpage... Please wait.")
        self.root.update()
        
        # First try with enhanced requests
        self.sentences, self.all_words = scrape_webpage(url)
        
        # If that fails or returns insufficient data, try with Selenium
        if (not self.sentences or not self.all_words or len(self.sentences) < 5) and SELENIUM_AVAILABLE:
            retry = messagebox.askyesno("Retry", 
                                      f"Standard scraping got {len(self.sentences) if self.sentences else 0} sentences.\nTry with browser automation (Selenium)?")
            if retry:
                self.question_label.config(text="Scraping with browser automation... Please wait.")
                self.root.update()
                self.sentences, self.all_words = scrape_with_selenium(url)
        
        if not self.sentences or not self.all_words:
            messagebox.showerror("Error", "Could not retrieve content from the URL.")
            self.question_label.config(text="Failed to scrape the webpage. Try a different URL.")
            return
        
        if len(self.sentences) < 3:
            messagebox.showwarning("Warning", f"Only found {len(self.sentences)} suitable sentences. Try a different webpage with more text content.")
        
        # Update stats
        self.update_stats()
        
        # Start the game
        self.next_question()
    
    def next_question(self):
        if not self.sentences:
            messagebox.showerror("Error", "No sentences available.")
            return
        
        # Choose a random sentence
        self.current_sentence = random.choice(self.sentences)
        
        # Create a fill-in-the-blank exercise
        result = create_fill_in_the_blank(self.current_sentence, self.all_words)
        if not result:
            # Try again with a different sentence
            self.next_question()
            return
        
        blanked_sentence, self.correct_answer, self.options = result
        
        # Update the question label
        self.question_label.config(text=blanked_sentence)
        
        # Update the option buttons
        for i, option in enumerate(self.options):
            self.option_buttons[i].config(text=option, state=tk.NORMAL, bg="#f0f0f0" if i % 2 == 0 else "#e8e8e8")
        
        # Disable the Next button until an answer is selected
        self.next_button.config(state=tk.DISABLED)
        
        # Clear stats
        self.stats_label.config(text="")
    
    def check_answer(self, selected_index):
        selected_answer = self.options[selected_index]
        correct_answer_lower = self.correct_answer.lower()
        
        # Clean the selected answer for comparison
        clean_selected = re.sub(r'[^\w\s]', '', selected_answer).lower()
        clean_correct = re.sub(r'[^\w\s]', '', correct_answer_lower).lower()
        
        # Highlight the selected button
        for i, button in enumerate(self.option_buttons):
            if i == selected_index:
                button.config(bg="#ffcccc" if clean_selected != clean_correct else "#ccffcc")
            else:
                button.config(bg="#f0f0f0" if i % 2 == 0 else "#e8e8e8")
        
        if clean_selected == clean_correct:
            messagebox.showinfo("Correct!", f"Great job! '{self.correct_answer}' is correct!")
            # Save the correctly guessed sentence
            self.saved_sentences.append(self.current_sentence)
            self.update_saved_text()
        else:
            messagebox.showerror("Wrong!", f"The correct answer is: '{self.correct_answer}'")
        
        # Disable option buttons
        for button in self.option_buttons:
            button.config(state=tk.DISABLED)
        
        # Enable Next button
        self.next_button.config(state=tk.NORMAL)
        
        # Update stats
        self.update_stats()
    
    def update_stats(self):
        """Update statistics display"""
        total_sentences = len(self.sentences) if self.sentences else 0
        saved_count = len(self.saved_sentences)
        stats_text = f"Sentences: {total_sentences} | Saved: {saved_count}"
        self.stats_label.config(text=stats_text)
    
    def update_saved_text(self):
        """Update the text widget with saved sentences"""
        self.saved_text.config(state=tk.NORMAL)
        self.saved_text.delete(1.0, tk.END)
        
        if self.saved_sentences:
            for i, sentence in enumerate(self.saved_sentences, 1):
                self.saved_text.insert(tk.END, f"{i}. {sentence}\n")
                self.saved_text.insert(tk.END, "-" * 50 + "\n")
        else:
            self.saved_text.insert(tk.END, "No saved sentences yet.\n")
        
        self.saved_text.config(state=tk.DISABLED)
        self.saved_text.see(tk.END)
    
    def on_window_resize(self, event):
        """Handle window resize events"""
        if event.widget == self.root:
            # Update question wraplength
            new_width = self.right_frame.winfo_width() - 40
            self.question_label.config(wraplength=max(300, new_width - 40))
            
            # Update option buttons wraplength
            for button in self.option_buttons:
                button.config(wraplength=max(300, new_width - 40))

def main():
    """Main function to run the application"""
    root = tk.Tk()
    
    # Set window icon and style
    try:
        root.iconbitmap(default='icon.ico')
    except:
        pass
    
    app = LanguageLearningApp(root)
    
    # Set initial window size and position
    root.geometry("1000x600")
    root.minsize(800, 500)
    
    # Center window on screen
    root.update_idletasks()
    width = root.winfo_width()
    height = root.winfo_height()
    x = (root.winfo_screenwidth() // 2) - (width // 2)
    y = (root.winfo_screenheight() // 2) - (height // 2)
    root.geometry(f'{width}x{height}+{x}+{y}')
    
    # Run the application
    root.mainloop()

if __name__ == "__main__":
    # Check for required packages
    try:
        import requests
        import beautifulsoup4
    except ImportError:
        print("Required packages not installed. Installing...")
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "requests", "beautifulsoup4"])
    
    main()