"""Local checks using fabricated counts only. Run with python3 from this directory or by path."""
import csv
import tempfile
from pathlib import Path
import model_review as mr


def fixture(n):
    frac = n=="4"
    mf = (mr.PAIR if frac else mr.PAIR[:1])+["model"]
    fields = mf+mr.GROUP+{"4":["term"],"5":[],"6":["timepoint"]}[n]
    rows, stats, groups = [], {}, {}
    for k in mr.grid(n):
        m = k[:len(mf)]
        a, s = k[len(mf):len(mf)+2]
        term = k[-1].split(": ")[1] if frac else "all"
        if a=="NA":
            a=s="Overall"
        key = (m[0],m[1] if frac else "",m[-1],a,s,term)
        groups[key] = dict(zip(["site","outcome","model","age","sex","period"],key),
            people=200,event_people=50,case_people=80,control_people=120,prediction_people=0 if frac else 80)
        stats[m] = dict(zip(mf,m),n_patients=2003,n_observations=3010,n_events=512,n_event_people=501,model_df=12)
        v = dict(zip(mr.HR,[1.1,0.8,1.4,.3]),lrt_p_value=.2) if frac else dict(
            zip(mr.RISK,[.2,.1,.3,.04,.4,.3,.5,.06]),lrt_p=.1)
        rows.append(dict(zip(fields,k),**v))
    return rows,list(stats.values()),list(groups.values())


def run():
    for n,size in zip("456",(160,44,132)):
        rows,stats,groups=fixture(n)
        result,summary=mr.review(n,rows,stats,groups)
        assert len(result[1])==size and all(r[-1]=="review" for r in result[1])
        assert summary[1][0][-4:]==[2005,500,12,"review"]
        with tempfile.TemporaryDirectory() as tmp:
            prefix=n+"_all_"+mr.NAMES[n]+"_cox_"
            for name,data in [(prefix+"results",rows),(prefix+"model_stats",stats),(n+"_support",groups)]:
                with (Path(tmp)/(name+".csv")).open("w",newline="") as f:
                    writer=csv.DictWriter(f,fieldnames=list(data[0]))
                    writer.writeheader()
                    writer.writerows(data)
            mr.main(n,Path(tmp))
            topic = {"4":"subsequent_fractures","5":"care_home","6":"mortality"}[n]
            root = Path(tmp)/"reporting"
            assert (root/topic/(prefix+"results_sdc.csv")).is_file()
            assert (root/"supporting_information"/(prefix+"model_stats_sdc.csv")).is_file()
            assert not list(Path(tmp).glob("*_sdc.csv"))
        try:
            mr.review(n,rows+rows[:1],stats,groups)
        except ValueError:
            pass
        else:
            raise AssertionError("duplicate accepted")
        groups[1]["event_people" if n=="4" else "prediction_people"]=7
        flagged=mr.review(n,rows,stats,groups)[0][1]
        assert sum(r[-1]=="withheld" for r in flagged)=={"4":1,"5":2,"6":6}[n]
        assert all(r[-2] is None for r in flagged if r[-1]=="withheld")
        stats[0]["n_event_people"]=7
        assert mr.review(n,rows,stats,groups)[1][1][0][-1]=="withheld"
        print("PASS",n,size,"rows, CSV, small groups, paired scenarios, totals and duplicate keys")
    rows,stats,groups=fixture("4")
    rows[0]["HR"]=9999
    assert mr.review("4",rows,stats,groups)[0][1][0][-1]=="incomplete"
    stats[0]["model_df"]=9999
    assert mr.review("4",rows,stats,[g for g in groups if (g["site"],g["outcome"],g["model"])!=("hip","hip","Fracture x period")])[0][1][0][-1]=="unavailable"
    print("PASS failed model and sentinel estimates")


def smoke():
    import subprocess
    # Only reroute the existing runner's synthetic scratch directory.
    script = Path("test_stage4_pipeline.R").read_text()
    with tempfile.TemporaryDirectory(dir=".",prefix="synthetic_review_") as tmp:
        tmp = Path(tmp)
        old = 'root <- tempfile("synthetic_stage4_")'
        cleanup = 'on.exit({setwd(old); unlink(root,recursive=TRUE)},add=TRUE)'
        mr.require(script.count(old)==1 and script.count(cleanup)==1)
        runner = tmp/"runner.R"
        runner.write_text(script.replace(old, 'root <- "' + tmp.as_posix() + '"')
                          .replace(cleanup,'on.exit(setwd(old),add=TRUE)'))
        subprocess.run(["opensafely","exec","r:v3","Rscript",str(runner)],check=True)
        for n in "456":
            mr.main(n,tmp/"output")
            prefix = n+"_all_"+mr.NAMES[n]+"_cox_"
            topic = {"4":"subsequent_fractures","5":"care_home","6":"mortality"}[n]
            with (tmp/"output"/"reporting"/topic/(prefix+"results_sdc.csv")).open() as f:
                from collections import Counter
                states = Counter(row["review_status"] for row in csv.DictReader(f))
                mr.require(states["review"]>0)
                print("PASS synthetic review",n,dict(states))


if __name__=="__main__":
    import sys
    run()
    if "--smoke" in sys.argv:
        smoke()
