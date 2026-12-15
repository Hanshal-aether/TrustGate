"""Build backend/app/data/agent_names.json: first names per country.
Faker locales for most countries; our own lists for Indian languages (Faker has no Telugu).
Run: python scripts/build_names.py   (needs `pip install faker`; the app itself does NOT need Faker)"""
import json, re, pathlib
from faker import Faker

COUNTRY_LOCALES = {
 "US":"en_US","GB":"en_GB","CA":"en_CA","AU":"en_AU","NZ":"en_NZ","IE":"en_IE","IN":"en_IN",
 "DE":"de_DE","AT":"de_AT","CH":"de_CH","FR":"fr_FR","BE":"nl_BE","NL":"nl_NL","ES":"es_ES",
 "MX":"es_MX","AR":"es_AR","CO":"es_CO","CL":"es_CL","BR":"pt_BR","PT":"pt_PT","IT":"it_IT",
 "SE":"sv_SE","NO":"no_NO","DK":"da_DK","FI":"fi_FI","PL":"pl_PL","CZ":"cs_CZ","RO":"ro_RO",
 "HU":"hu_HU","GR":"el_GR","TR":"tr_TR","ID":"id_ID","VN":"vi_VN","PH":"fil_PH","JP":"ja_JP",
 "KR":"ko_KR","CN":"zh_CN","TW":"zh_TW","SA":"ar_SA","AE":"ar_AE","IL":"he_IL","RU":"ru_RU",
 "UA":"uk_UA","TH":"th_TH","ZA":"en_US",
}
INDIAN = {
 "te":"Priya Lakshmi Sravani Anusha Divya Swathi Harika Keerthi Sireesha Bhavani Madhavi Padma Rajeshwari Sandhya Vasavi Lavanya Haritha Mounika Navya Pavani Ravali Sushma Tejaswini Vijaya Anitha Radhika Sowmya Deepthi Sruthi Spandana Ramesh Suresh Venkat Srinivas Krishna Naresh Mahesh Harsha Karthik Kiran Pavan Praveen Rakesh Sandeep Sai Teja Vamsi Venu Vijay Anil Arun Bharath Chaitanya Dinesh Ganesh Hari Jagadeesh Kalyan Madhu Murali Nagesh Prasad Raghu Rajesh Ravi Satish Sudheer Tarun Uday Varun Yashwanth Ajay Balaji Charan Deepak Eswar Gopi Hemanth Jayanth Lokesh Manoj Nikhil Pradeep Rohit Sathwik Siva Vinay",
 "ta":"Priya Kavitha Meena Lakshmi Divya Anjali Deepa Revathi Sangeetha Shalini Vidya Janani Nandhini Gayathri Bharathi Kumar Murugan Arun Karthik Ganesh Vijay Suresh Ramesh Senthil Prakash Saravanan Dinesh Mani Selvam Hari Naveen Vignesh Balaji Siva Rajan Anand Kannan",
 "kn":"Kavya Shruthi Divya Anitha Pooja Meghana Chaitra Deepika Ramya Sowmya Suma Harsha Manjunath Prakash Naveen Ravi Santhosh Suresh Vinay Girish Kiran Mahesh Nagaraj Praveen Rajesh Srinivas Umesh Yogesh",
 "ml":"Anjana Meera Sreelakshmi Divya Athira Neethu Remya Anitha Lekha Sneha Arun Anil Rahul Vishnu Sanjay Manu Jithin Nikhil Sreejith Rajesh Biju Deepak Hari Kiran Praveen Suresh",
 "mr":"Sneha Pooja Rutuja Sayali Shweta Pratiksha Snehal Mayuri Aarti Neha Amol Sachin Prasad Rohan Swapnil Omkar Nilesh Ganesh Sagar Vishal Yogesh Pranav Akshay",
 "bn":"Riya Moumita Sreya Debasmita Ananya Piyali Sohini Tanushree Arpita Subhasree Sourav Debashis Arnab Abhijit Soumya Anirban Partha Rajib Subhajit Tanmoy Dipanjan Rahul Indranil",
 "gu":"Hetal Krupa Nisha Pooja Riddhi Dhara Jinal Mansi Ketan Hardik Jignesh Nirav Chirag Parth Bhavin Kunal Mehul Jay Dhruv Vatsal",
 "pa":"Simran Gurpreet Harleen Jasleen Manpreet Navneet Amrita Kiran Harpreet Jaspreet Gurdeep Amandeep Karan Rajveer Arshdeep Sukhman Mandeep Balwinder Tejinder",
 "hi":"Priya Neha Pooja Anjali Riya Sneha Kavita Sunita Ritu Nidhi Swati Meera Rahul Amit Rohit Vikram Ankit Sandeep Manish Deepak Sachin Vivek Gaurav Nitin Ajay Sanjay Rajat Varun Mohit Karan Arjun",
}
ONLY_LATIN = re.compile(r"^[A-Za-z][A-Za-z'\- ]{1,19}$")
# Non-Latin locales: keep only names that are plain Latin (romanised); others are skipped.
def clean(n):
    n = n.strip()
    return n if ONLY_LATIN.match(n) else None

def pool(locale):
    f = Faker(locale); f.seed_instance(1)
    out = set()
    for fn in (f.first_name_male, f.first_name_female):
        for _ in range(4000):
            try: c = clean(fn())
            except Exception: break
            if c: out.add(c)
    return sorted(out)

pools = {}
for cc, loc in COUNTRY_LOCALES.items():
    try: p = pool(loc)
    except Exception as e: print("skip", cc, loc, e); continue
    if len(p) >= 15: pools[cc] = p
    else: print("too few latin names, skipped", cc, len(p))
ROMANISED = {
 "JP":"Yuki Haruka Sakura Aoi Hana Mei Rin Yui Takumi Haruto Ren Sota Kenji Hiroshi Akira Daiki Yuto Kaito Naoki Satoshi",
 "KR":"Minji Jiwoo Soyeon Yuna Hyejin Seoyeon Jisoo Eunji Minjun Seojun Joon Hyun Jihoon Dongwook Sungmin Taeyang",
 "CN":"Wei Li Mei Lin Xiaoyu Jing Ying Hao Ming Jun Yan Fang Chen Yue Bo Lei Xin Tao",
 "TW":"Wei Mei Ting Yu Chia Hsin Jun Ming Hao Yi Ling Chen",
 "RU":"Anna Olga Elena Natasha Irina Svetlana Maria Dmitri Ivan Sergei Alexei Nikolai Andrei Pavel Maxim Viktor",
 "UA":"Oksana Olena Iryna Natalia Kateryna Andriy Taras Oleksandr Mykola Bohdan Yaroslav Dmytro",
 "GR":"Eleni Maria Katerina Sofia Georgia Nikos Giorgos Dimitris Yannis Kostas Panagiotis Christos",
 "VN":"Linh Lan Mai Huong Trang Anh Minh Hung Tuan Duc Thanh Quang Nam Long",
 "TH":"Napat Somchai Pim Ploy Mali Anan Kanya Suda Chai Niran Ratree",
 "SA":"Fatima Aisha Noura Sara Layla Mariam Omar Khalid Ahmed Yusuf Faisal Abdullah Hassan",
 "IL":"Noa Maya Tamar Shira Yael Dana Daniel David Yossi Avi Eitan Omer Noam",
}
for cc, s in ROMANISED.items(): pools.setdefault(cc, sorted(set(s.split())))
for lang, s in INDIAN.items():
    pools[f"IN-{lang}"] = sorted(set(s.split()))
# international fallback: union of English-ish and a few big pools
intl = set()
for cc in ("US","GB","CA","AU"):  # common English-language names only, so the fallback never looks odd
    intl |= set(pools.get(cc, []))
pools["INTL"] = sorted(intl)
out = pathlib.Path(__file__).resolve().parents[1] / "backend/app/data/agent_names.json"
out.write_text(json.dumps(pools, ensure_ascii=False, separators=(",", ":")))
print(len(pools), "pools,", sum(map(len, pools.values())), "names ->", out)
for k in ("IN","IN-te","US","DE","JP","INTL"):
    print(k, len(pools.get(k, [])), pools.get(k, [])[:8])
